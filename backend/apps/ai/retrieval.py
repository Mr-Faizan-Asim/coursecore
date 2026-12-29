"""Retrieval for the tutor agent (RAG over a course's lessons).

Stage 1 ranks lessons with PostgreSQL full-text search (``tsvector``/``tsquery``,
backed by the ``lesson_search_idx`` GIN index). Stage 2 splits the best lessons
into paragraphs and re-ranks them by term overlap, returning compact chunks
for the prompt. A pure-Python ranker is used on non-PostgreSQL databases.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db import connection

from apps.courses.models import Lesson

from . import text as T


@dataclass
class Chunk:
    lesson_id: int
    lesson_title: str
    module_title: str
    text: str
    score: float

    def as_dict(self) -> dict:
        return asdict(self)


def _fts_lessons(course_id: int, terms: list[str], limit: int) -> list[Lesson]:
    query = SearchQuery(" | ".join(terms), search_type="raw", config="english")
    # Same expression as the ``lesson_search_idx`` GIN index so PostgreSQL can use it.
    vector = SearchVector("title", "content", config="english")
    return list(
        Lesson.objects.filter(module__course_id=course_id)
        .annotate(search=vector, rank=SearchRank(vector, query))
        .filter(search=query)
        .select_related("module")
        .order_by("-rank")[:limit]
    )


def _python_lessons(course_id: int, terms: set[str], limit: int) -> list[Lesson]:
    lessons = list(Lesson.objects.filter(module__course_id=course_id).select_related("module"))
    scored = [
        (T.overlap_score(terms, f"{lesson.title} {lesson.title} {lesson.content}"), lesson)
        for lesson in lessons
    ]
    scored = [s for s in scored if s[0] > 0]
    scored.sort(key=lambda s: -s[0])
    return [lesson for _, lesson in scored[:limit]]


def search_course(course_id: int, query: str, *, k: int = 4, lesson_limit: int = 5) -> list[Chunk]:
    terms = sorted({t for t in T.tokenize(query) if t.isascii() and t.replace("-", "").isalnum()})
    if not terms:
        return []
    safe_terms = [t.replace("-", "") for t in terms if t.replace("-", "")]

    if connection.vendor == "postgresql" and safe_terms:
        lessons = _fts_lessons(course_id, safe_terms, lesson_limit)
        if not lessons:  # stemming mismatch etc. — fall back to the lexical ranker
            lessons = _python_lessons(course_id, set(terms), lesson_limit)
    else:
        lessons = _python_lessons(course_id, set(terms), lesson_limit)

    term_set = set(terms)
    chunks: list[Chunk] = []
    for rank, lesson in enumerate(lessons):
        lesson_boost = 1.0 / (rank + 1)
        blocks = T.paragraphs(lesson.content) or [lesson.content[:800]]
        for block in blocks:
            score = T.overlap_score(term_set, block) + 0.25 * lesson_boost
            chunks.append(
                Chunk(
                    lesson_id=lesson.pk,
                    lesson_title=lesson.title,
                    module_title=lesson.module.title,
                    text=T.strip_markdown(block)[:900],
                    score=round(score, 4),
                )
            )
    chunks.sort(key=lambda c: -c.score)
    return [c for c in chunks if c.score > 0.25][:k] or chunks[:1]
