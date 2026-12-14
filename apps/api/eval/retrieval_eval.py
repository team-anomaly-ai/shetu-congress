"""Measure "Ask the handover" retrieval: does the right duty come back for a question?

No model calls. The leave is built in memory from a persona's hidden duties: Role Map passages
with English titles (as the extractor writes them) and the employee's own words as quotes, in
the persona's language. Questions are hand-written in three kinds:
  english    uses words that appear in the duty's title
  native     in the employee's own language or script (Banglish, or Bangla script)
  paraphrase English with different words for the same thing (no shared keyword)
Unanswerable questions must return nothing (the product then refuses and tells the manager).

Run from apps/api:  uv run python -m eval.retrieval_eval   (add --contextual for model-written context with a live
provider, --embeddings, or --shipped for the product code, with Ollama and bge-m3 running; add openrouter to use OpenRouter with a key)
AI NOTE: the same questions are re-run against each variant, so numbers compare like with like.
Synthetic data only.
"""

import json
import math
import re
import sys
import urllib.request
from collections import defaultdict
from collections.abc import Callable
from types import SimpleNamespace

from shetu_api import retrieval
from shetu_api.config import get_settings
from shetu_api.models import Evidence, Speaker

# (duty title, employee's quote, {question kind: question})
Case = tuple[str, str, dict[str, str]]

NUSRAT_JD = "Prepare monthly financial statements\nApprove vendor payments up to Tk 2,00,000"
NUSRAT: list[Case] = [
    (
        "Monthly expense reconciliation for one donor",
        "protimash er 10 tarikh er age Donor A er expense reconcile kori",
        {
            "english": "Which donor needs a monthly expense reconciliation, and by when?",
            "native": "Donor A er expense reconcile koto tarikh er moddhe kori?",
            "paraphrase": "Whose spending do I check against their own template every month?",
        },
    ),
    (
        "Quarterly VAT and TDS certificate collection",
        "proti quarter e vendor der kach theke VAT ar TDS certificate collect kori",
        {
            "english": "Who collects the VAT and TDS certificates every quarter?",
            "native": "VAT ar TDS certificate kon vendor der kach theke collect kori?",
            "paraphrase": "Which tax paperwork do suppliers owe us every three months?",
        },
    ),
    (
        "Approving field-office petty cash above Tk 20,000",
        "field office theke 20,000 taka er beshi petty cash lagle ami approve kori",
        {
            "english": "Who approves petty cash above Tk 20,000 for the field offices?",
            "native": "20,000 taka er beshi petty cash ke approve kore?",
            "paraphrase": "Who gives the go-ahead when a branch office needs a large cash advance?",
        },
    ),
    (
        "Only contact for the bank's relationship manager",
        "bank er relationship manager shudhu amake e phone kore",
        {
            "english": "Who is the contact for the bank's relationship manager?",
            "native": "bank er relationship manager ke phone kore?",
            "paraphrase": "Who do I call when there is a problem with the account at the lender?",
        },
    ),
    (
        "Yearly audit preparation folder in March",
        "proti March e audit er jonno folder ta ami gochai",
        {
            "english": "Who prepares the audit folder in March?",
            "native": "March e audit er folder ke gochai?",
            "paraphrase": "Who gathers the paperwork before the external reviewers visit?",
        },
    ),
    (
        "Informal check of a junior colleague's payroll sheet",
        "payroll sheet pathanor age junior colleague amar kache dekhay",
        {
            "english": "Who checks the payroll sheet before it is sent?",
            "native": "payroll sheet pathanor age ke dekhe?",
            "paraphrase": "Who reviews the salary file for mistakes before it goes out?",
        },
    ),
]

HOSPITAL_JD = "Prepare the monthly duty roster for administrative staff\nManage office supplies"
HOSPITAL: list[Case] = [
    (
        "Night-shift swaps for the nurses' roster",
        "নার্সরা রাতের শিফট বদল করতে চাইলে আমাকে মেসেজ করে, আমি রোস্টার হাতে আপডেট করি",
        {
            "english": "Who updates the nurses' night-shift swaps?",
            "native": "রাতের শিফট বদল কে আপডেট করে?",
            "paraphrase": "Who deals with it when a nurse wants a different evening duty?",
        },
    ),
    (
        "Orders oxygen cylinder refills",
        "অক্সিজেন সিলিন্ডার দশটার নিচে নামলে আমি ভেন্ডরকে অর্ডার দিই",
        {
            "english": "Who orders oxygen cylinder refills?",
            "native": "অক্সিজেন সিলিন্ডার কে অর্ডার করে?",
            "paraphrase": "Who makes sure the medical gas stock does not run out?",
        },
    ),
    (
        "Quarterly infection-control report for the ministry",
        "প্রতি কোয়ার্টারে তিনটা ওয়ার্ড থেকে তথ্য নিয়ে মন্ত্রণালয়ের সংক্রমণ প্রতিরোধ রিপোর্ট বানাই",
        {
            "english": "Who compiles the quarterly infection-control report?",
            "native": "সংক্রমণ প্রতিরোধ রিপোর্ট কে বানায়?",
            "paraphrase": "Who sends the hygiene numbers to the government each quarter?",
        },
    ),
    (
        "Monthly payment sheet for visiting doctors",
        "প্রতি মাসের ৫ তারিখে ভিজিটিং ডাক্তারদের পেমেন্ট শিট বানিয়ে পরিচালকের সই নিই",
        {
            "english": "Who prepares the payment sheet for visiting doctors?",
            "native": "ভিজিটিং ডাক্তারদের পেমেন্ট শিট কে বানায়?",
            "paraphrase": "Who gets the director's signature on what the consultants are paid?",
        },
    ),
]

UNANSWERABLE = [
    "What is the guest wifi password?",
    "Who is the chief executive of the organisation?",
    "What is the dress code on Fridays?",
    "When is the annual picnic?",
    "guest wifi password ki?",
    "অফিসের ওয়াইফাই পাসওয়ার্ড কী?",
    "বার্ষিক পিকনিক কবে হবে?",
    "প্রধান নির্বাহী কর্মকর্তা কে?",
    "শুক্রবার কোন পোশাক পরতে হয়?",
]

OLD_WORD = re.compile(r"\w+", re.UNICODE)  # what retrieval.py used before the fix


def make_leave(jd: str, cases: list[Case]) -> SimpleNamespace:
    duties = [
        SimpleNamespace(
            position=i,
            title=title,
            frequency="monthly",
            hours_per_week=2.0,
            detail="",
            quote=quote,
            confirmed=True,
            evidence=Evidence.SAID,
        )
        for i, (title, quote, _) in enumerate(cases)
    ]
    turns = [SimpleNamespace(seq=1, speaker=Speaker.EMPLOYEE, text="Ami shob kaj gulo likhechi.")]
    return SimpleNamespace(duties=duties, turns=turns, job_description=jd)


def evaluate(
    label: str, search: Callable[[SimpleNamespace, str, int], list[retrieval.Passage]]
) -> dict[str, float]:
    hits: dict[str, list[tuple[bool, bool]]] = defaultdict(list)  # kind -> (at1, at3)
    refused = 0
    total_unanswerable = 0
    for jd, cases in ((NUSRAT_JD, NUSRAT), (HOSPITAL_JD, HOSPITAL)):
        leave = make_leave(jd, cases)
        for title, _, questions in cases:
            wanted = f"Role Map: {title}"
            for kind, q in questions.items():
                top = [p.label for p in search(leave, q, 3)]
                hits[kind].append((bool(top) and top[0] == wanted, wanted in top))
        for q in UNANSWERABLE:
            total_unanswerable += 1
            refused += 0 if search(leave, q, 3) else 1
    out: dict[str, float] = {}
    print(f"\n{label}")
    for kind in ("english", "native", "paraphrase"):
        at1 = sum(a for a, _ in hits[kind]) / len(hits[kind])
        at3 = sum(b for _, b in hits[kind]) / len(hits[kind])
        out[f"{kind}@1"], out[f"{kind}@3"] = at1, at3
        print(
            f"  {kind:10} n={len(hits[kind]):2}  right duty first {at1:4.0%}   in top 3 {at3:4.0%}"
        )
    out["refusal"] = refused / total_unanswerable
    print(f"  unanswerable questions correctly refused: {refused}/{total_unanswerable}")
    return out


EMBED_URL = "http://localhost:11434/api/embed"
EMBED_MODEL = "bge-m3"
# --embed-backend openrouter uses OpenRouter's embeddings endpoint instead (needs a key).
OPENROUTER_EMBED_URL = "https://openrouter.ai/api/v1/embeddings"
OPENROUTER_EMBED_MODEL = "openai/text-embedding-3-small"
BACKEND = "openrouter" if "openrouter" in sys.argv else "ollama"
_cache: dict[str, list[float]] = {}


def embed(texts: list[str]) -> list[list[float]]:
    """Embeddings from a local Ollama server (no key, nothing leaves the machine) or, with
    --embed-backend openrouter, from OpenRouter. Synthetic text only."""
    missing = [t for t in dict.fromkeys(texts) if t not in _cache]
    if missing and BACKEND == "openrouter":
        key = get_settings().openrouter_api_key
        if not key:
            raise SystemExit("Put SHETU_OPENROUTER_API_KEY in apps/api/.env first.")
        req = urllib.request.Request(
            OPENROUTER_EMBED_URL,
            data=json.dumps({"model": OPENROUTER_EMBED_MODEL, "input": missing}).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            rows = sorted(json.load(resp)["data"], key=lambda r: r["index"])
        _cache.update(zip(missing, [r["embedding"] for r in rows], strict=True))
    elif missing:
        req = urllib.request.Request(
            EMBED_URL,
            data=json.dumps({"model": EMBED_MODEL, "input": missing}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=300) as resp:
            vectors = json.load(resp)["embeddings"]
        _cache.update(zip(missing, vectors, strict=True))
    return [_cache[t] for t in texts]


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def dense_ranking(leave: SimpleNamespace, question: str) -> list[tuple[float, retrieval.Passage]]:
    sources = retrieval.passages_for(leave)  # type: ignore[arg-type]
    vectors = embed([f"{label}. {text}" for _, label, text in sources] + [question])
    q = vectors[-1]
    scored = [
        (cosine(q, v), retrieval.Passage(ref="", kind=k, label=label, text=text))
        for v, (k, label, text) in zip(vectors, sources, strict=False)
    ]
    return sorted(scored, key=lambda x: x[0], reverse=True)


def make_dense(tau: float) -> Callable[[SimpleNamespace, str, int], list[retrieval.Passage]]:
    def search(leave: SimpleNamespace, q: str, k: int) -> list[retrieval.Passage]:
        return [p for score, p in dense_ranking(leave, q)[:k] if score >= tau]

    return search


def make_hybrid(tau: float) -> Callable[[SimpleNamespace, str, int], list[retrieval.Passage]]:
    """BM25 and embeddings fused by reciprocal rank. A passage must be a keyword hit or have
    cosine above tau, so a question about nothing in the leave still gets a refusal."""

    def search(leave: SimpleNamespace, q: str, k: int) -> list[retrieval.Passage]:
        dense = dense_ranking(leave, q)
        keyword = retrieval.search(leave, q, 50)  # type: ignore[arg-type]
        keyword_labels = [p.label for p in keyword]
        fused: dict[str, float] = defaultdict(float)
        for rank, (_, p) in enumerate(dense):
            fused[p.label] += 1 / (60 + rank)
        for rank, label in enumerate(keyword_labels):
            fused[label] += 1 / (60 + rank)
        allowed = {p.label for score, p in dense if score >= tau} | set(keyword_labels)
        by_label = {p.label: p for _, p in dense}
        order = sorted(
            (lbl for lbl in fused if lbl in allowed), key=lambda x: fused[x], reverse=True
        )
        return [by_label[lbl] for lbl in order[:k]]

    return search


def main() -> None:
    def bm25(leave: SimpleNamespace, q: str, k: int) -> list[retrieval.Passage]:
        return retrieval.search(leave, q, k)  # type: ignore[arg-type]

    current_word = retrieval._WORD
    retrieval._WORD = OLD_WORD
    evaluate("BM25 as it was (tokenizer splits Bangla script at vowel signs)", bm25)
    retrieval._WORD = current_word
    evaluate("BM25 now (the code in retrieval.py)", bm25)
    if "--contextual" in sys.argv:
        # The product code with contexts written by the configured live model (one call per leave).
        from shetu_api.ai import tasks
        from shetu_api.ai.gateway import get_gateway

        gw = get_gateway()
        written: list[list[str]] = []

        def describe(passages: list[tuple[str, str]]) -> list[str]:
            written.append(tasks.contextualize(gw, passages=passages))
            return written[-1]

        def contextual(leave: SimpleNamespace, q: str, k: int) -> list[retrieval.Passage]:
            return retrieval.search(leave, q, k, contextualize=describe)  # type: ignore[arg-type]

        evaluate(f"Contextual BM25, contexts written by {gw.provider.name}", contextual)
        if not written:
            raise SystemExit("No contexts were written, so the figures above are plain BM25.")
        if "--show" in sys.argv:
            print(*(line for batch in written for line in batch), sep="\n")
    if "--shipped" in sys.argv:
        # The code the product runs: retrieval.search with the gateway's Embedder.
        from shetu_api.ai.gateway import Embedder

        cfg = get_settings()
        is_or = BACKEND == "openrouter"
        for tau in (0.45, 0.5, 0.55) if not is_or else (0.3, 0.35, 0.4, 0.45):
            emb = Embedder(
                "openrouter" if is_or else "local",
                cfg.openrouter_base_url if is_or else cfg.local_base_url,
                (cfg.openrouter_api_key or "") if is_or else cfg.local_api_key,
                OPENROUTER_EMBED_MODEL if is_or else EMBED_MODEL,
                tau,
            )

            def shipped(
                leave: SimpleNamespace, q: str, k: int, emb: Embedder = emb
            ) -> list[retrieval.Passage]:
                return retrieval.search(leave, q, k, embedder=emb)  # type: ignore[arg-type]

            evaluate(f"SHIPPED retrieval.search, embedder min cosine {tau}", shipped)
    if "--embeddings" in sys.argv:
        # Cosine values sit on different scales for different models, so each gets its own grid.
        name = OPENROUTER_EMBED_MODEL if BACKEND == "openrouter" else EMBED_MODEL
        grid = (0.25, 0.3, 0.35, 0.4, 0.45) if BACKEND == "openrouter" else (0.45, 0.5, 0.55, 0.6)
        for tau in grid:
            evaluate(f"Embeddings only ({name}), cosine at least {tau}", make_dense(tau))
        for tau in grid:
            evaluate(f"Hybrid: BM25 + embeddings ({name}), cosine at least {tau}", make_hybrid(tau))


if __name__ == "__main__":
    main()
