"""Evaluation: how much of the work that is NOT in the job description does each method find?

Synthetic only. A simulated employee (a model that knows the persona's hidden duties) is
interviewed four ways, and a judge model marks each duty the method found against the answer key.
Run from apps/api:

    uv run python -m eval.run_eval --personas nusrat,arif --arms shetu,form,chatbot --runs 1
    uv run python -m eval.run_eval --report-only      # rebuild eval/results/results.md only

A fair comparison gives every interview the same number of questions, and lets another model play
the employee and the judge than the one being tested:

    uv run python -m eval.run_eval --arms form,shetu --questions 8 --runs 3 \\
        --method-provider groq --out eval/results_equal      # add --hard for the vague employee
    uv run python -m eval.run_eval --retrospective 8 --out eval/results_haiku   # no model calls

AI NOTE: this uses the live providers from apps/api/.env and never records replies into
fixtures/replay (recording is switched off below). It makes hundreds of model calls.
AI NOTE: the simulated employee and the judge are models too. Results show how the methods
compare under one simulation, not how real people behave. The limits are written into results.md.
"""

import argparse
import json
import statistics
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from eval.personas import LANGUAGE_STYLE, PERSONAS, Persona
from shetu_api.ai import tasks
from shetu_api.ai.gateway import TOKEN_USE, AIError, Gateway, build_provider
from shetu_api.ai.schemas import ExtractedDuty
from shetu_api.config import Settings, get_settings
from shetu_api.domain.rules import check_evidence, quote_is_grounded

Turns = list[tuple[str, str]]

QUESTIONS = 12  # the same number the app asks (MAX_QUESTIONS in services.py); see --questions
ARMS = ("checklist", "form", "chatbot", "shetu")
ALL_ARMS = (*ARMS, "shetu_local")  # shetu_local is run on request, never by default
ARM_NAMES = {
    "checklist": "Job-description checklist",
    "form": "Fixed form, 8 generic questions",
    "chatbot": "General chatbot, 6 turns",
    "shetu": "Shetu interview",
    "shetu_local": "Shetu interview on a local model (interviewer and extractor)",
}
OUT = Path(__file__).parent / "results"
# AI NOTE: --hard switches to an employee who answers vaguely first, the way real people often do,
# and names an unwritten item only when a question asks for specifics. A fixed form cannot ask a
# follow-up, so this mode tests adaptive questioning. It favours follow-up by construction, which
# is why it is reported separately from the standard employee and never mixed with it.
HARD = False

FORM_QUESTIONS = [
    "What are your main duties?",
    "Which reports or submissions do you prepare, and when are they due?",
    "What do you approve or sign?",
    "Which people outside your team contact you?",
    "Which systems or files do you use?",
    "What happens at particular times of the year?",
    "What do your colleagues rely on you for?",
    "Is there anything else we should know?",
]


class SimAnswer(BaseModel):
    answer: str = Field(description="The employee's next message, one to four sentences.")


class BotReply(BaseModel):
    reply: str = Field(description="The assistant's message, under 250 words.")


class Verdict(BaseModel):
    index: int = Field(description="Index of the found duty, as given.")
    label: Literal["hidden", "job_description", "not_supported"]
    key: str | None = Field(
        default=None,
        description="Required when the label is hidden: the key item's name, exactly as listed.",
    )
    reason: str = Field(description="One short sentence.")


class Judgement(BaseModel):
    verdicts: list[Verdict]


def retry[T](fn: Callable[[], T], what: str) -> T:
    """Model calls fail now and then (rate limits, bad JSON). Wait and try again, patiently:
    free tiers answer 429 for a minute or more."""
    for attempt in range(1, 9):
        try:
            return fn()
        except AIError as exc:
            print(f"    retry {attempt} for {what}: {str(exc)[:90]}")
            time.sleep(min(15 * attempt, 120))
    return fn()


def render(turns: Turns, you: str = "YOU", other: str = "ASSISTANT") -> str:
    return "\n".join(f"{other if s == 'shetu' else you}: {t}" for s, t in turns)


STANDARD_RULES = (
    "Rules: answer only what the last message asks, in one to four sentences, the way a real "
    "person writes in a chat. Be truthful. Never list your whole job at once. Mention one of "
    "the unwritten items only when the last message asks about that kind of work (reports "
    "with deadlines, approvals and signatures, people outside the team, yearly or quarterly "
    "work, things colleagues rely on you for, systems only you can open, what would break "
    "first) or asks about it directly. If the message is vague, for example 'what do you "
    "do?', describe only your written job description. Never invent duties that are not "
    "listed above. Never say why you are on leave."
)
HARD_RULES = (
    "Rules: answer in one short sentence, the way a busy person writes in a chat. Be truthful. "
    "Your first answer to a broad question about any kind of work is vague: say you handle a few "
    "things, or the usual ones, without naming an unwritten item. Name a specific unwritten item "
    "only when the last message asks for specifics: which one, who, how large, how often, or what "
    "exactly. A generic question such as 'anything else?' gets 'no, I think that covers it'. "
    "Never invent duties that are not listed above. Never say why you are on leave."
)


def sim_answer(gw: Gateway, p: Persona, turns: Turns) -> str:
    facts = "\n".join(f"- {h.title}: {h.fact}" for h in p.hidden)
    system = (
        f"You are {p.name}, {p.title}. You are about to go on a long planned leave and someone is "
        f"helping you hand your job over. Write in {LANGUAGE_STYLE[p.language]}.\n\n"
        f"YOUR WRITTEN JOB DESCRIPTION:\n{p.job_description}\n\n"
        f"WORK YOU DO THAT IS NOT WRITTEN DOWN (private facts):\n{facts}\n\n"
        + (HARD_RULES if HARD else STANDARD_RULES)
    )
    body = f"CONVERSATION SO FAR:\n{render(turns)}\n\nWrite your next message."
    return retry(
        lambda: gw.run(
            task="eval_sim_employee", system=system, prompt=body, schema=SimAnswer
        ).answer.strip(),
        "simulated employee",
    )


def extract(gw: Gateway, p: Persona, turns: Turns) -> list[ExtractedDuty]:
    return retry(
        lambda: tasks.extract_duties(gw, job_description=p.job_description, turns=turns).duties,
        "extract duties",
    )


def run_form(gw: Gateway, p: Persona, agent: Gateway) -> tuple[Turns, list[ExtractedDuty]]:
    turns: Turns = []
    for q in FORM_QUESTIONS:
        turns.append(("shetu", q))
        turns.append(("employee", sim_answer(gw, p, turns)))
    return turns, extract(agent, p, turns)


def run_chatbot(gw: Gateway, p: Persona, agent: Gateway) -> tuple[Turns, list[ExtractedDuty]]:
    system = "You are a helpful general-purpose AI assistant."
    first = (
        "I am going on leave for about six months. Please help me write a handover plan for my "
        f"job so my colleagues can cover it. This is my job description:\n{p.job_description}"
    )
    turns: Turns = [("employee", first)]
    for i in range(6):
        body = (
            f"CONVERSATION:\n{render(turns, you='USER', other='ASSISTANT')}\n\nReply to the user."
        )
        reply = retry(
            lambda body=body: agent.run(
                task="eval_chatbot", system=system, prompt=body, schema=BotReply
            ).reply.strip(),
            "chatbot",
        )
        turns.append(("shetu", reply))
        if i < 5:
            turns.append(("employee", sim_answer(gw, p, turns)))
    return turns, extract(agent, p, turns)


def run_shetu(
    gw: Gateway, p: Persona, extract_every: int, agent: Gateway
) -> tuple[Turns, list[ExtractedDuty]]:
    """The interview as the app runs it. `agent` serves the interviewer and the extractor (the
    product's own AI); `gw` plays the simulated employee."""
    turns: Turns = []
    found: list[ExtractedDuty] = []
    for i in range(QUESTIONS):
        q = retry(
            lambda found=found: tasks.next_question(
                agent,
                job_description=p.job_description,
                turns=turns,
                duty_titles=[d.title for d in found],
                language="auto",
            ),
            "next question",
        )
        turns.append(("shetu", q.question))
        turns.append(("employee", sim_answer(gw, p, turns)))
        if (i + 1) % extract_every == 0 or i == QUESTIONS - 1:
            found = extract(agent, p, turns)
    return turns, found


def run_checklist(p: Persona) -> tuple[Turns, list[ExtractedDuty]]:
    """Today's practice: a handover checklist copied from the job description. No model calls."""
    lines = [ln.strip(" -•\t") for ln in p.job_description.splitlines()[1:] if ln.strip()]
    duties = [
        ExtractedDuty(
            title=ln[:60],
            detail=ln,
            frequency="ad_hoc",
            hours_per_week=0,
            evidence="documented",
            quote=ln,
        )
        for ln in lines
    ]
    return [], duties


def judge(
    gw: Gateway, p: Persona, duties: list[ExtractedDuty], indices: list[int] | None = None
) -> dict[int, Verdict]:
    """Mark found duties against the key, five at a time. A model sometimes answers for only
    some of the duties, so anything missing is asked again (up to three rounds)."""
    key = "\n".join(f"- {h.key}: {h.title}. {h.fact}" for h in p.hidden)
    system = (
        "You mark the output of a duty-finding method against an answer key. For every found "
        "duty (by its index) give exactly one label: hidden = it describes the same piece of "
        "work as one key item (give that key's name in the key field); job_description = it "
        "restates a line of the written job description; not_supported = neither. The same "
        "topic is not enough: it must be the same responsibility. If a found duty covers "
        "several key items, give its best match. Be strict. Return one verdict for every "
        "index you are given."
    )
    verdicts: dict[int, Verdict] = {}
    todo = list(range(len(duties))) if indices is None else list(indices)
    for _ in range(3):
        todo = [i for i in todo if i not in verdicts]
        for start in range(0, len(todo), 5):
            batch = todo[start : start + 5]
            found = "\n".join(
                f"[{i}] {duties[i].title} | {duties[i].detail} | quote: {duties[i].quote or 'none'}"
                for i in batch
            )
            body = (
                f"WRITTEN JOB DESCRIPTION:\n{p.job_description}\n\n"
                f"ANSWER KEY (hidden duties):\n{key}\n\nFOUND DUTIES:\n{found}"
            )
            result = retry(
                lambda body=body: gw.run(
                    task="eval_judge", system=system, prompt=body, schema=Judgement
                ),
                "judge",
            )
            for v in result.verdicts:
                if v.index in batch:
                    verdicts[v.index] = v
        if all(i in verdicts for i in todo):
            break
    return verdicts


def resolve_key(key: str | None, reason: str, valid_keys: set[str]) -> str | None:
    """The judge sometimes names the key only in its reason. Accept either, never a made-up one."""
    if key in valid_keys:
        return key
    named = [k for k in valid_keys if k in reason]
    return named[0] if len(named) == 1 else None


def score(
    gw: Gateway, p: Persona, arm: str, turns: Turns, duties: list[ExtractedDuty]
) -> dict[str, object]:
    employee_words = "\n".join(t for s, t in turns if s == "employee")
    rows: list[dict[str, object]] = []
    downgraded = 0
    for d in duties:
        evidence, _, flag = check_evidence(d.evidence, d.quote, employee_words, p.job_description)
        downgraded += flag is not None  # rule R1
        rows.append({"title": d.title, "detail": d.detail, "quote": d.quote, "evidence": evidence})
    verdicts = judge(gw, p, duties) if arm != "checklist" else {}
    keys_found: set[str] = set()
    keys_evidenced: set[str] = set()
    unsupported = 0
    valid_keys = {h.key for h in p.hidden}
    for i, row in enumerate(rows):
        v = verdicts.get(i)
        label = "job_description" if arm == "checklist" else (v.label if v else "not_supported")
        row["label"] = label
        row["reason"] = v.reason if v else ("job description line" if arm == "checklist" else "")
        found_key = resolve_key(v.key if v else None, str(row["reason"]), valid_keys)
        row["key"] = found_key
        if label == "hidden" and found_key:
            keys_found.add(found_key)
            if row["evidence"] in ("said", "documented"):
                keys_evidenced.add(found_key)
        elif label == "not_supported":
            unsupported += 1
    n_hidden = len(p.hidden)
    return {
        "persona": p.id,
        "arm": arm,
        "hidden_total": n_hidden,
        "hidden_found": len(keys_found),
        "hidden_evidenced": len(keys_evidenced),
        "recall": len(keys_found) / n_hidden,
        "recall_evidenced": len(keys_evidenced) / n_hidden,
        "duties_found": len(rows),
        "not_supported": unsupported,
        "r1_downgraded": downgraded,
        "keys_found": sorted(keys_found),
        "turns": [{"speaker": s, "text": t} for s, t in turns],
        "duties": rows,
    }


def run_one(
    gw: Gateway, p: Persona, arm: str, extract_every: int, agent: Gateway
) -> dict[str, object]:
    """gw plays the employee and the judge; agent runs the method, whichever it is."""
    if arm == "checklist":
        turns, duties = run_checklist(p)
    elif arm == "form":
        turns, duties = run_form(gw, p, agent)
    elif arm == "chatbot":
        turns, duties = run_chatbot(gw, p, agent)
    else:
        turns, duties = run_shetu(gw, p, extract_every, agent)
    return score(gw, p, arm, turns, duties)


def mean_range(values: list[float]) -> str:
    if not values:
        return "n/a"
    lo, hi = min(values), max(values)
    text = f"{statistics.mean(values) * 100:.0f}%"
    return text if len(values) == 1 or lo == hi else f"{text} ({lo * 100:.0f} to {hi * 100:.0f})"


MODEL_SETTING = {
    "anthropic": "anthropic_model",
    "groq": "groq_model",
    "gemini": "gemini_model",
    "openrouter": "openrouter_model",
    "local": "local_model",
}


def active_model(settings: Settings, provider: str) -> str:
    return str(getattr(settings, MODEL_SETTING.get(provider, ""), provider))


def arm_name(arm: str, runs: list[dict[str, Any]]) -> str:
    """Shetu's name carries its question budget. Runs from before --questions asked 12."""
    if arm != "shetu":
        return ARM_NAMES[arm]
    asked = sorted({int(r.get("questions", 12)) for r in runs if r["arm"] == arm})
    return f"{ARM_NAMES[arm]}, {' or '.join(map(str, asked))} questions"


def retrospective(budget: int) -> None:
    """What the saved interviews had shown by question `budget`, without any model call. A hidden
    duty counts when a duty matched to it quotes words from the first `budget` answers.

    AI NOTE: an estimate, not a run. The extraction had read the whole conversation, and an
    interviewer that knew it had fewer questions might have asked others.
    """
    by_id = {p.id: p for p in PERSONAS}
    early = full = total = 0
    for f in sorted((OUT / "raw").glob("*-shetu-*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        answers = [t["text"] for t in r["turns"] if t["speaker"] == "employee"]
        first = "\n".join(answers[:budget])
        hidden = {h.key for h in by_id[r["persona"]].hidden}
        found = {d["key"] for d in r["duties"] if d["label"] == "hidden" and d["key"] in hidden}
        by_then = {
            d["key"]
            for d in r["duties"]
            if d["key"] in found and quote_is_grounded(d["quote"], first)
        }
        early, full, total = early + len(by_then), full + len(found), total + len(hidden)
        late = ", ".join(sorted(found - by_then)) or "none"
        print(f"{r['persona']:15} {len(by_then)} of {len(hidden)}; found later: {late}")
    print(f"first {budget} questions: {early} of {total}; whole interview: {full} of {total}")


def report() -> None:
    raw = sorted((OUT / "raw").glob("*.json"))
    runs = [json.loads(f.read_text(encoding="utf-8")) for f in raw]
    if not runs:
        print("no runs found")
        return
    settings = get_settings()
    lines = [
        "# Evaluation results (synthetic)",
        "",
        f"Generated {date.today().isoformat()} from {len(runs)} runs in `eval/results/raw/`. "
        "Every person, employer and duty is invented. Nothing here is a study of real people.",
        "",
        "## What was measured",
        "",
        "A simulated employee (a model that knows the persona's hidden duties) was asked about "
        "its job by four methods. A judge model then marked every duty each method found "
        "against the answer key. **Hidden-duty recall** is the share of hidden duties found. "
        "**Evidenced recall** counts only duties that the method backs with the employee's "
        "exact words (rule R1) or the job description. **Unsupported** is the share of found "
        "duties that match neither the key nor the job description.",
        "",
        "## Results by method",
        "",
        "| Method | Runs | Hidden-duty recall | Evidenced recall | Duties found | Unsupported |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for arm in ALL_ARMS:
        rs = [r for r in runs if r["arm"] == arm]
        if not rs:
            continue
        unsup = [r["not_supported"] / r["duties_found"] if r["duties_found"] else 0.0 for r in rs]
        lines.append(
            f"| {arm_name(arm, runs)} | {len(rs)} | {mean_range([r['recall'] for r in rs])} | "
            f"{mean_range([r['recall_evidenced'] for r in rs])} | "
            f"{statistics.mean(r['duties_found'] for r in rs):.1f} | {mean_range(unsup)} |"
        )
    lines += ["", "## Results by persona (hidden-duty recall)", ""]
    arms_present = [a for a in ALL_ARMS if any(r["arm"] == a for r in runs)]
    lines.append(
        "| Persona | Hidden duties | " + " | ".join(arm_name(a, runs) for a in arms_present) + " |"
    )
    lines.append("| --- | --- | " + " | ".join("---" for _ in arms_present) + " |")
    for p in PERSONAS:
        cells = []
        for a in arms_present:
            rs = [r["recall"] for r in runs if r["persona"] == p.id and r["arm"] == a]
            cells.append(mean_range(rs))
        if any(c != "n/a" for c in cells):
            lines.append(
                f"| {p.name} ({p.language}) | {len(p.hidden)} | " + " | ".join(cells) + " |"
            )
    modes = sorted({str(r.get("employee_mode", "standard")) for r in runs})
    lines += [
        "",
        "## Simulated employee",
        "",
        "Mode: "
        + ", ".join(modes)
        + ". "
        + (
            "The employee answers vaguely first and names an unwritten item only when asked "
            "for specifics, so this tests follow-up questions; a fixed form cannot ask one."
            if "hard" in modes
            else "The employee is cooperative: it names an unwritten item whenever a question "
            "touches that kind of work."
        ),
    ]
    recorded = sorted({str(r["cloud_model"]) for r in runs if r.get("cloud_model")})
    methods = sorted({str(r["method_model"]) for r in runs if r.get("method_model")})
    if recorded and methods:
        models_text = (
            f"The methods (interviewer, chatbot, extractor) ran on {', '.join(methods)}. The "
            f"simulated employee and the judge ran on {', '.join(recorded)}."
        )
    elif recorded:
        models_text = (
            f"Recorded in the run files: {', '.join(f'`{m}`' for m in recorded)}. The simulated "
            "employee, the interviewer, the chatbot, the extractor and the judge all used the "
            "gateway with that setting, so differences between methods come from the method."
        )
    else:  # older runs did not record it, so this is the current setting, not a record
        models_text = (
            f"Not recorded in these run files. Current setting: provider `{settings.ai_provider}`, "
            f"model `{active_model(settings, settings.ai_provider)}`, fallback list "
            f"`{settings.ai_fallback or 'none'}`. If the fallback list is not empty, either model "
            "may have answered any call."
        )
    lines += [
        "",
        "## Models",
        "",
        models_text,
        "",
        "## Limits, stated plainly",
        "",
        "- The simulated employee and the judge are models, and they share model families with "
        "the methods being tested. Results compare methods under one simulation; they do not "
        "predict how real employees behave.",
        "- The job-description checklist finds no hidden duty by construction: it copies the "
        "written description, which is how handover checklists are made today. It is the "
        "baseline, not a competitor that was tried and lost.",
        "- Every method's output goes through the same extractor, so differences come from "
        "the questions asked, not from the extraction.",
        "- The judge's matches have not all been checked by hand. `matches.md` lists every "
        "match so a person can check them; the count of corrections is recorded below once "
        "someone does.",
        "- Few runs per cell. Read the ranges, not only the means.",
        "- This does not test the rules engine (cover plans, signing limits, return guard): "
        "those are deterministic code with unit tests, not something a simulation measures.",
        "",
        "Hand-check status: not done yet.",
        "",
    ]
    (OUT / "results.md").write_text("\n".join(lines), encoding="utf-8")
    match_lines = [
        "# Matches to hand-check",
        "",
        "Mark any wrong match and record the count in results.md.",
        "",
    ]
    for r in runs:
        match_lines.append(f"## {r['persona']} / {arm_name(r['arm'], runs)}")
        match_lines.append("")
        match_lines.append("| Found duty | Evidence | Label | Key | Reason | Correct? |")
        match_lines.append("| --- | --- | --- | --- | --- | --- |")
        for d in r["duties"]:
            title = str(d["title"]).replace("|", "/")
            reason = str(d["reason"]).replace("|", "/")
            match_lines.append(
                f"| {title} | {d['evidence']} | {d['label']} | {d['key'] or ''} | {reason} | |"
            )
        match_lines.append("")
    (OUT / "matches.md").write_text("\n".join(match_lines), encoding="utf-8")
    print(f"wrote {OUT / 'results.md'} and {OUT / 'matches.md'}")


def rejudge(gw: Gateway) -> None:
    """Ask the judge again about stored duties that never got a verdict (empty reason)."""
    by_id = {p.id: p for p in PERSONAS}
    for f in sorted((OUT / "raw").glob("*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        if r["arm"] == "checklist":
            continue
        missing = [i for i, d in enumerate(r["duties"]) if not d.get("reason")]
        if not missing:
            continue
        duties = [
            ExtractedDuty(
                title=d["title"],
                detail=d["detail"] or "",
                frequency="ad_hoc",
                hours_per_week=0,
                evidence="suggested",
                quote=d["quote"],
            )
            for d in r["duties"]
        ]
        verdicts = judge(gw, by_id[r["persona"]], duties, missing)
        for i, v in verdicts.items():
            r["duties"][i].update(label=v.label, key=v.key, reason=v.reason)
        f.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"re-judged {len(verdicts)} of {len(missing)} duties in {f.name}")


def rescore() -> None:
    """Recompute the numbers in existing raw files from their stored judge labels."""
    by_id = {p.id: p for p in PERSONAS}
    for f in sorted((OUT / "raw").glob("*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        valid = {h.key for h in by_id[r["persona"]].hidden}
        found: set[str] = set()
        evidenced: set[str] = set()
        unsupported = 0
        for d in r["duties"]:
            key = resolve_key(d.get("key"), str(d.get("reason", "")), valid)
            d["key"] = key
            if d["label"] == "hidden" and key:
                found.add(key)
                if d["evidence"] in ("said", "documented"):
                    evidenced.add(key)
            elif d["label"] == "not_supported":
                unsupported += 1
        total = r["hidden_total"]
        r.update(
            hidden_found=len(found),
            hidden_evidenced=len(evidenced),
            recall=len(found) / total,
            recall_evidenced=len(evidenced) / total,
            not_supported=unsupported,
            keys_found=sorted(found),
        )
        f.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"rescored {f.name}: recall {r['recall']:.0%}")


def main() -> None:
    global OUT, HARD, QUESTIONS
    ap = argparse.ArgumentParser()
    ap.add_argument("--personas", default=",".join(p.id for p in PERSONAS))
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--extract-every", type=int, default=1)
    ap.add_argument(
        "--local-model",
        default="",
        help="Ollama model name for the shetu_local arm (default: SHETU_LOCAL_MODEL)",
    )
    ap.add_argument(
        "--hard",
        action="store_true",
        help="employee answers vaguely first and gives specifics only when asked",
    )
    ap.add_argument(
        "--out",
        default="",
        help="results folder (default eval/results); use another one to keep runs apart",
    )
    ap.add_argument(
        "--questions",
        type=int,
        default=QUESTIONS,
        help="questions Shetu may ask; 8 matches the fixed form",
    )
    ap.add_argument(
        "--method-provider",
        default="",
        help="provider that runs every method, without a fallback; the configured one then only "
        "plays the employee and the judge",
    )
    ap.add_argument(
        "--retrospective",
        type=int,
        default=0,
        metavar="N",
        help="estimate from saved runs what the first N questions had found; no model calls",
    )
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--rescore", action="store_true", help="recompute numbers from stored labels")
    ap.add_argument(
        "--rejudge", action="store_true", help="ask the judge again where a verdict is missing"
    )
    args = ap.parse_args()
    if args.out:
        OUT = Path(args.out)
    HARD, QUESTIONS = args.hard, args.questions
    if args.retrospective:
        retrospective(args.retrospective)
        return
    (OUT / "raw").mkdir(parents=True, exist_ok=True)
    if args.rejudge:
        settings = get_settings().model_copy(update={"ai_record": False})
        rejudge(Gateway(build_provider(settings)))
        args.rescore = True
    if args.rescore:
        rescore()
        args.report_only = True
    if not args.report_only:
        settings = get_settings().model_copy(update={"ai_record": False})
        if settings.ai_provider == "replay":
            raise SystemExit("Set SHETU_AI_PROVIDER to a live provider in apps/api/.env first.")
        gw = Gateway(build_provider(settings))
        local_gw = None
        local_model_name = ""
        if "shetu_local" in args.arms.split(","):
            local_settings = settings.model_copy(update={"ai_provider": "local", "ai_fallback": ""})
            if args.local_model:
                local_settings = local_settings.model_copy(update={"local_model": args.local_model})
            local_model_name = local_settings.local_model
            local_gw = Gateway(build_provider(local_settings))
        method_gw, method_model = gw, ""
        if args.method_provider:
            ms = settings.model_copy(
                update={"ai_provider": args.method_provider, "ai_fallback": ""}
            )
            method_gw = Gateway(build_provider(ms))
            method_model = f"{args.method_provider}:{active_model(ms, args.method_provider)}"
        wanted = set(args.personas.split(","))
        for p in (p for p in PERSONAS if p.id in wanted):
            for arm in args.arms.split(","):
                for run in range(1, args.runs + 1):
                    path = OUT / "raw" / f"{p.id}-{arm}-{run}.json"
                    if path.exists():
                        print(f"skip {path.name} (exists)")
                        continue
                    t0 = time.time()
                    agent = local_gw if arm == "shetu_local" and local_gw else method_gw
                    result = run_one(gw, p, arm, args.extract_every, agent)
                    if arm in ("shetu", "shetu_local"):
                        result["questions"] = QUESTIONS
                    if method_model:
                        result["method_model"] = method_model
                    result["employee_mode"] = "hard" if HARD else "standard"
                    result["cloud_model"] = (
                        f"{settings.ai_provider}:{active_model(settings, settings.ai_provider)}"
                        + (f" (fallback {settings.ai_fallback})" if settings.ai_fallback else "")
                    )
                    if arm == "shetu_local":
                        result["model"] = local_model_name  # which local model made this run
                    path.write_text(
                        json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8"
                    )
                    print(
                        f"{p.id:15} {arm:10} run {run}: recall {result['recall']:.0%}, "
                        f"found {result['duties_found']}, unsupported {result['not_supported']} "
                        f"({time.time() - t0:.0f}s)"
                    )
                    if TOKEN_USE["input"] or TOKEN_USE["output"]:
                        print(
                            f"    Anthropic tokens so far: {TOKEN_USE['input']:,} in, "
                            f"{TOKEN_USE['output']:,} out"
                        )
    report()


if __name__ == "__main__":
    main()
