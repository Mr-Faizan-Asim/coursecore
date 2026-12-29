"""Small, dependency-free text utilities used by retrieval and the offline engine."""

from __future__ import annotations

import re
from collections import Counter
from itertools import pairwise

STOPWORDS = frozenset(
    """
    a about above after again against all also am an and any are as at be because been
    before being below between both but by can could did do does doing down during each
    few for from further had has have having he her here hers herself him himself his how
    i if in into is it its itself just let me more most my myself no nor not now of off on
    once only or other our ours ourselves out over own same she should so some such than
    that the their theirs them themselves then there these they this those through to too
    under until up very was we were what when where which while who whom why will with
    would you your yours yourself yourselves use used using uses one two three may might
    must shall like make makes made get gets got way ways many much often every new well
    lesson lessons course module learn learning explain tell please know want need
    something thing things example examples e.g i.e etc via within without across per
    """.split()
)

_WORD = re.compile(r"[A-Za-z][A-Za-z0-9+#\-]*")
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'`(])")
_MD_NOISE = re.compile(r"(`{1,3}|\*\*|__|#+\s|>\s|\[|\]\([^)]*\))")


def normalize(word: str) -> str:
    word = word.lower().strip("-")
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("sses", "xes", "ches", "shes")):
        return word[:-2]
    if len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokenize(text: str, *, keep_stopwords: bool = False) -> list[str]:
    tokens = [normalize(m.group()) for m in _WORD.finditer(text or "")]
    if keep_stopwords:
        return tokens
    return [t for t in tokens if t not in STOPWORDS and len(t) > 2]


def strip_markdown(text: str) -> str:
    return _MD_NOISE.sub("", text or "")


def sentences(text: str) -> list[str]:
    clean = strip_markdown(text)
    parts: list[str] = []
    for line in clean.splitlines():
        line = line.strip(" -*\t")
        if not line:
            continue
        parts.extend(s.strip() for s in _SENTENCE.split(line) if s.strip())
    return parts


def paragraphs(text: str) -> list[str]:
    blocks = re.split(r"\n\s*\n", text or "")
    return [b.strip() for b in blocks if len(b.strip()) > 40]


def overlap_score(query_terms: set[str], text: str) -> float:
    if not query_terms:
        return 0.0
    terms = tokenize(text)
    if not terms:
        return 0.0
    counts = Counter(terms)
    hits = sum(1 for t in query_terms if t in counts)
    density = sum(counts[t] for t in query_terms) / len(terms)
    return hits / len(query_terms) + density


def key_phrases(text: str, k: int = 10) -> list[str]:
    """Return the ``k`` most salient words/bigrams (frequency-weighted, stopword-free)."""

    words = [m.group() for m in _WORD.finditer(strip_markdown(text))]
    lowered = [w.lower() for w in words]
    # Count by normalised form but report the most frequent surface form ("kubernetes").
    surface: dict[str, Counter[str]] = {}
    for w in lowered:
        if w in STOPWORDS or len(w) <= 3 or w.isdigit():
            continue
        surface.setdefault(normalize(w), Counter())[w] += 1
    unigrams = Counter(
        {forms.most_common(1)[0][0]: sum(forms.values()) for forms in surface.values()}
    )
    bigrams: Counter[str] = Counter()
    for a, b in pairwise(lowered):
        if a in STOPWORDS or b in STOPWORDS or len(a) < 3 or len(b) < 3:
            continue
        bigrams[f"{a} {b}"] += 1

    scored: dict[str, float] = {}
    for phrase, count in bigrams.items():
        if count >= 2:
            scored[phrase] = count * 2.2
    for word, count in unigrams.items():
        if not any(word in phrase.split() for phrase in scored):
            scored[word] = count + (0.5 if len(word) > 7 else 0)

    ranked = sorted(scored.items(), key=lambda kv: (-kv[1], kv[0]))
    return [phrase for phrase, _ in ranked[:k]]
