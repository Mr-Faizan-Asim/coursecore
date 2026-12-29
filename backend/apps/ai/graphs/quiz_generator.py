"""Quiz Generator agent.

    START → extract_concepts → generate_questions → validate_questions ─┬─> finalize → END
                                        ▲                                │ (problems & budget)
                                        └──────── repair_questions ◀─────┘

Validation is deterministic (exactly four distinct options, a valid answer key,
no duplicate prompts, the requested count) so a model can never ship a broken
quiz; the repair step either asks the LLM to fix the listed problems or applies
deterministic fixes offline.
"""

from __future__ import annotations

import json
from typing import TypedDict

from django.conf import settings
from langgraph.graph import END, START, StateGraph

from .. import offline
from ..llm import LLMService
from ..schemas import KeyConcepts, QuizDraft, QuizQuestionDraft
from .base import Trace, traced

SYSTEM = (
    "You write high-quality multiple-choice assessment items. Each question tests one "
    "concept from the lesson, has exactly four plausible options with one unambiguous "
    "correct answer, avoids 'all/none of the above', and includes a one-sentence "
    "explanation grounded in the lesson text."
)


class QuizState(TypedDict, total=False):
    lesson_title: str
    content: str
    num_questions: int
    concepts: list[str]
    draft: dict
    problems: list[str]
    repairs: int
    trace: Trace


def validate(draft: dict, expected: int) -> tuple[list[dict], list[str]]:
    """Return (valid_questions, problems)."""

    valid: list[dict] = []
    problems: list[str] = []
    prompts: set[str] = set()
    for i, q in enumerate(draft.get("questions") or []):
        choices = [str(c).strip() for c in q.get("choices") or []]
        label = f"Question {i + 1}"
        if not str(q.get("prompt", "")).strip():
            problems.append(f"{label}: empty prompt")
            continue
        if len(choices) != 4 or len({c.lower() for c in choices}) != 4 or not all(choices):
            problems.append(f"{label}: needs exactly four distinct, non-empty options")
            continue
        if not 0 <= int(q.get("correct_index", -1)) < 4:
            problems.append(f"{label}: correct_index out of range")
            continue
        key = q["prompt"].strip().lower()
        if key in prompts:
            problems.append(f"{label}: duplicate question")
            continue
        prompts.add(key)
        valid.append({**q, "choices": choices})
    if len(valid) < expected:
        problems.append(f"Only {len(valid)} valid question(s); {expected} requested")
    return valid[:expected], problems


def build_quiz_generator(llm: LLMService):
    max_repairs = settings.AI_MAX_REVISIONS

    @traced("extract_concepts", "Extract key concepts")
    def extract_concepts(state: QuizState) -> dict:
        n = state["num_questions"]
        result = llm.structured(
            KeyConcepts,
            system="Extract the most important, testable concepts from the lesson.",
            prompt=(
                f"Return {n + 4} key concepts (1-3 words each) from:\n\n{state['content'][:8000]}"
            ),
            fallback=lambda: KeyConcepts(concepts=offline.concepts(state["content"], k=n + 6)),
        )
        concepts = [c for c in dict.fromkeys(c.strip() for c in result.concepts) if c]
        return {"concepts": concepts, "repairs": 0, "_detail": ", ".join(concepts[:5])}

    @traced("generate_questions", "Write questions")
    def generate_questions(state: QuizState) -> dict:
        n = state["num_questions"]
        result = llm.structured(
            QuizDraft,
            system=SYSTEM,
            prompt=(
                f"Lesson: {state['lesson_title']}\nKey concepts: {', '.join(state['concepts'])}\n"
                f"Write exactly {n} questions.\n\nLesson text:\n{state['content'][:8000]}"
            ),
            fallback=lambda: offline.quiz(
                title=state["lesson_title"],
                content=state["content"],
                key_concepts=state["concepts"],
                num_questions=n,
            ),
        )
        return {"draft": result.model_dump(), "_detail": f"{len(result.questions)} drafted"}

    @traced("validate_questions", "Validate")
    def validate_questions(state: QuizState) -> dict:
        valid, problems = validate(state["draft"], state["num_questions"])
        draft = {**state["draft"], "questions": valid}
        return {
            "draft": draft,
            "problems": problems,
            "_detail": "All checks passed" if not problems else f"{len(problems)} problem(s)",
        }

    @traced("repair_questions", "Repair")
    def repair_questions(state: QuizState) -> dict:
        n = state["num_questions"]
        have = state["draft"].get("questions") or []

        def offline_fix() -> QuizDraft:
            used = {q["prompt"] for q in have}
            extra = offline.quiz(
                title=state["lesson_title"],
                content=state["content"],
                key_concepts=state["concepts"][::-1],
                num_questions=n,
            )
            fresh = [q for q in extra.questions if q.prompt not in used]
            questions = [QuizQuestionDraft.model_validate(q) for q in have] + fresh
            return QuizDraft(title=state["draft"].get("title", "Quiz"), questions=questions[:n])

        result = llm.structured(
            QuizDraft,
            system=SYSTEM,
            prompt=(
                f"Fix these problems and return exactly {n} valid questions:\n- "
                + "\n- ".join(state["problems"])
                + f"\n\nCurrent draft:\n{json.dumps(state['draft'])[:8000]}"
                + f"\n\nLesson text:\n{state['content'][:6000]}"
            ),
            fallback=offline_fix,
        )
        repairs = state.get("repairs", 0) + 1
        return {"draft": result.model_dump(), "repairs": repairs, "_detail": f"Attempt {repairs}"}

    @traced("finalize", "Finalise")
    def finalize(state: QuizState) -> dict:
        count = len(state["draft"].get("questions") or [])
        return {"_detail": f"{count} question(s) ready"}

    def route(state: QuizState) -> str:
        if not state.get("problems") or state.get("repairs", 0) >= max_repairs:
            return "finalize"
        return "repair"

    graph = StateGraph(QuizState)
    graph.add_node("extract_concepts", extract_concepts)
    graph.add_node("generate_questions", generate_questions)
    graph.add_node("validate_questions", validate_questions)
    graph.add_node("repair_questions", repair_questions)
    graph.add_node("finalize", finalize)
    graph.add_edge(START, "extract_concepts")
    graph.add_edge("extract_concepts", "generate_questions")
    graph.add_edge("generate_questions", "validate_questions")
    graph.add_conditional_edges(
        "validate_questions", route, {"repair": "repair_questions", "finalize": "finalize"}
    )
    graph.add_edge("repair_questions", "validate_questions")
    graph.add_edge("finalize", END)
    return graph.compile()
