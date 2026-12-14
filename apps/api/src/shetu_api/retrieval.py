"""Retrieval for "Ask the handover": find the passages of one leave that answer a question.

The leave's own sources (confirmed duties with their quotes, what the employee said in the
interview, the job description) are split into passages and found in two ways that work together.
Before indexing, a model can write one line of context for each passage (Contextual Retrieval), so
a passage is also found by words it does not contain. The context is used for search only: a
returned passage is always the original text.

1. Keyword search (BM25, the standard keyword-ranking formula). It works on Bangla, English and
   Banglish because it compares words, it is deterministic, and it needs nothing outside this file.
2. Meaning search (embeddings), only when an embedder is configured. It finds the right duty when
   the question uses different words ("who calls the lender?" for a bank relationship manager).

A passage counts when either method finds it. If the embedder fails or is not configured, keyword
search alone answers, so the feature never breaks. The model then writes an answer only from these
passages (rule: cite or refuse).

A cover link has no account, so its questions are answered only from the passages about the duties
it holds (see visible_to).
"""

import hashlib
import json
import math
import re
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import structlog

from shetu_api.domain.rules import normalize
from shetu_api.models import AssignmentStatus, Evidence, Leave, Speaker

log = structlog.get_logger()

# AI NOTE: plain \w+ breaks Bangla script at every vowel sign and conjunct, so a word like
# "অক্সিজেন" became "অক", "স", "জ", "ন" and fragments such as "কর" matched unrelated passages.
# The Bengali block (U+0980 to U+09FF) is added so a Bangla word stays one token.
_WORD = re.compile(r"[\w" + chr(0x0980) + "-" + chr(0x09FF) + "]+", re.UNICODE)
# Common words in English and Banglish that carry no meaning for retrieval.
_STOP = set(
    [
        "a",
        "an",
        "the",
        "and",
        "or",
        "of",
        "to",
        "in",
        "on",
        "for",
        "with",
        "at",
        "by",
        "from",
        "is",
        "are",
        "was",
        "were",
        "be",
        "it",
        "this",
        "that",
        "what",
        "which",
        "who",
        "how",
        "when",
        "where",
        "do",
        "does",
        "did",
        "i",
        "you",
        "he",
        "she",
        "they",
        "we",
        "my",
        "your",
        "her",
        "his",
        "their",
        "our",
        "me",
        "ami",
        "tumi",
        "apni",
        "ki",
        "ke",
        "kon",
        "er",
        "e",
        "o",
        "ar",
        "na",
        "hoy",
        "kore",
        "kori",
        "ache",
        "chilo",
        "theke",
        "jonno",
        "shathe",
        "ta",
        "te",
    ]
)

# A question needs at least this much evidence before the model is asked to answer.
MIN_SCORE = 1.0
K1 = 1.5
B = 0.75


@dataclass(frozen=True)
class Passage:
    ref: str  # P1, P2... in the order given to the model
    kind: str  # duty, interview, job_description
    label: str  # what the source is, for people
    text: str


def _tokens(text: str) -> list[str]:
    return [t for t in (w.lower() for w in _WORD.findall(text)) if len(t) > 1 and t not in _STOP]


def passages_for(leave: Leave) -> list[tuple[str, str, str]]:
    """(kind, label, text) for every source of this leave."""
    out: list[tuple[str, str, str]] = []
    for d in sorted(leave.duties, key=lambda d: d.position):
        if not d.confirmed and d.evidence.value == "suggested":
            continue  # an unconfirmed suggestion is not part of the handover (rule R2)
        parts = [d.title, f"({d.frequency}, about {d.hours_per_week:g} h a week)"]
        if d.detail:
            parts.append(d.detail)
        if d.quote:
            whose = "In the employee's words" if d.evidence == Evidence.SAID else "Job description"
            parts.append(f'{whose}: "{d.quote}"')
        out.append(("duty", f"Role Map: {d.title}", " ".join(parts)))
    for t in sorted(leave.turns, key=lambda t: t.seq):
        if t.speaker == Speaker.EMPLOYEE and t.text.strip():
            out.append(("interview", f"Interview, answer {t.seq}", t.text.strip()))
    for i, line in enumerate(
        (ln.strip(" -•\t") for ln in leave.job_description.splitlines()), start=1
    ):
        if len(line) > 3:
            out.append(("job_description", f"Job description, line {i}", line))
    return out


def visible_to(leave: Leave, holder: str) -> set[tuple[str, str, str]]:
    """The passages a cover colleague's link may be answered from.

    SECURITY: the Role Map entries of the duties they hold by an approved assignment, and an
    interview answer or job description line only when every duty quoted in it is one of those.
    One answer often describes several duties, so quoting one of theirs is not enough. A passage
    that quotes no duty cannot be tied to anyone and is left out: such a question is refused and
    goes to the manager.
    """
    held = {
        d.id
        for d in leave.duties
        if any(
            a.cover_person_id == holder and a.status == AssignmentStatus.APPROVED
            for a in d.assignments
        )
    }
    own_entries = {f"Role Map: {d.title}" for d in leave.duties if d.id in held}
    others = {f"Role Map: {d.title}" for d in leave.duties if d.id not in held}
    quotes = [(normalize(d.quote), d.id in held) for d in leave.duties if d.quote]
    out = set()
    for kind, label, text in passages_for(leave):
        if kind == "duty":
            allowed = label in own_entries - others
        else:
            said = normalize(text)
            allowed = {mine for quote, mine in quotes if quote and quote in said} == {True}
        if allowed:
            out.add((kind, label, text))
    return out


class Embedder(Protocol):
    min_cosine: float

    def embed(self, texts: list[str]) -> list[list[float]]: ...


# AI NOTE: passage vectors are kept in this process only (never stored), so an unchanged passage
# is embedded once. The cap stops the cache growing without limit on a long-running server.
_VECTORS: dict[str, list[float]] = {}
_VECTOR_CAP = 4096


def _embed(embedder: Embedder, texts: list[str]) -> list[list[float]]:
    missing = [t for t in dict.fromkeys(texts) if t not in _VECTORS]
    if missing:
        if len(_VECTORS) + len(missing) > _VECTOR_CAP:
            _VECTORS.clear()
        _VECTORS.update(zip(missing, embedder.embed(missing), strict=True))
    return [_VECTORS[t] for t in texts]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


# Given (label, text) for every passage, returns one line of context for each, in order.
Contextualizer = Callable[[list[tuple[str, str]]], list[str]]

# AI NOTE: like the vectors, contexts live in this process only. The key is the content of all the
# passages, so any change to the handover writes them again. A failed call is not retried for a few
# minutes: otherwise every question, also from a cover link, would cost a model call.
_CONTEXTS: dict[str, list[str]] = {}
_FAILED: dict[str, float] = {}
_CONTEXT_CAP = 256
RETRY_AFTER_SECONDS = 300.0


def _contexts(sources: list[tuple[str, str, str]], contextualize: Contextualizer) -> list[str]:
    """One context per source; blanks when the model cannot provide them."""
    passages = [(label, text) for _, label, text in sources]
    key = hashlib.sha256(json.dumps(passages, ensure_ascii=False).encode()).hexdigest()
    if key in _CONTEXTS:
        return _CONTEXTS[key]
    blank = [""] * len(sources)
    if key in _FAILED and time.monotonic() - _FAILED[key] < RETRY_AFTER_SECONDS:
        return blank
    try:
        made = contextualize(passages)
        if len(made) != len(sources):
            raise ValueError(f"expected {len(sources)} contexts, got {len(made)}")
    except Exception as exc:  # network, quota, bad reply: search the passages alone
        log.warning("retrieval.contextualizer_failed", error=str(exc)[:200])
        if len(_FAILED) >= _CONTEXT_CAP:
            _FAILED.clear()
        _FAILED[key] = time.monotonic()
        return blank
    if len(_CONTEXTS) >= _CONTEXT_CAP:
        _CONTEXTS.clear()
    _CONTEXTS[key] = made
    return made


def _keyword_hits(
    sources: list[tuple[str, str, str]], question: str, allowed: set[int]
) -> list[int]:
    """Indexes of the allowed passages BM25 finds, best first; empty when nothing is relevant enough.

    AI NOTE: word weights come from all passages, also those not allowed. Counted over one or two
    passages alone, every word looks common, the scores stay under MIN_SCORE and a cover colleague
    with one duty would be refused everything."""
    docs = [_tokens(f"{label} {text}") for _, label, text in sources]
    query = set(_tokens(question))
    if not query:
        return []
    n = len(docs)
    avg = sum(len(d) for d in docs) / n or 1.0
    df = Counter(t for d in docs for t in set(d))
    scored: list[tuple[float, int]] = []
    for i, doc in enumerate(docs):
        tf = Counter(doc)
        score = 0.0
        for term in query:
            if term not in tf:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            freq = tf[term]
            score += idf * freq * (K1 + 1) / (freq + K1 * (1 - B + B * len(doc) / avg))
        if score > 0 and i in allowed:
            scored.append((score, i))
    scored.sort(reverse=True)
    if not scored or scored[0][0] < MIN_SCORE:
        return []
    return [i for score, i in scored if score >= MIN_SCORE / 2]


def _meaning_hits(
    sources: list[tuple[str, str, str]], question: str, embedder: Embedder
) -> list[int]:
    """Indexes of the passages whose meaning is close to the question, closest first."""
    vectors = _embed(embedder, [f"{label}. {text}" for _, label, text in sources] + [question])
    asked = vectors[-1]
    scored = [(_cosine(asked, v), i) for i, v in enumerate(vectors[:-1])]
    scored.sort(reverse=True)
    return [i for score, i in scored if score >= embedder.min_cosine]


def search(
    leave: Leave,
    question: str,
    k: int = 4,
    embedder: Embedder | None = None,
    contextualize: Contextualizer | None = None,
    holder: str | None = None,
) -> list[Passage]:
    """The k best passages for the question, best first; empty when nothing is relevant enough.

    Meaning matches come first, then keyword matches the meaning search did not find. With no
    embedder, or when it fails, keyword matches alone are returned. With a holder (a cover link),
    only the passages that person may see are returned."""
    sources = passages_for(leave)
    if not sources:
        return []
    mine = None if holder is None else visible_to(leave, holder)
    allowed = {i for i, s in enumerate(sources) if mine is None or s in mine}
    indexed = sources
    if contextualize is not None:
        indexed = [
            (kind, label, f"{context} {text}" if context else text)
            for (kind, label, text), context in zip(
                sources, _contexts(sources, contextualize), strict=True
            )
        ]
    order = _keyword_hits(indexed, question, allowed)
    if embedder is not None:
        try:
            meaning = [i for i in _meaning_hits(indexed, question, embedder) if i in allowed]
            order = meaning + [i for i in order if i not in meaning]
        except Exception as exc:  # network, quota, bad reply: fall back to keywords
            log.warning("retrieval.embedder_failed", error=str(exc)[:200])
    return [
        Passage(ref=f"P{n + 1}", kind=sources[i][0], label=sources[i][1], text=sources[i][2])
        for n, i in enumerate(order[:k])
    ]
