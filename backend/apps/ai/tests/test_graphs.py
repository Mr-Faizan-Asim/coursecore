import pytest
from django.test import override_settings

from apps.ai import offline
from apps.ai.graphs import (
    build_course_designer,
    build_grading_assistant,
    build_quiz_generator,
    build_tutor,
)
from apps.ai.llm import LLMService, LLMUnavailable
from apps.ai.retrieval import search_course
from apps.ai.schemas import CourseOutline, OutlineReview, TutorIntent
from apps.ai.services import graph_diagrams

from .fakes import FakeChatModel

pytestmark = pytest.mark.django_db


def nodes(state) -> list[str]:
    return [t["node"] for t in state["trace"]]


# --- Course designer ------------------------------------------------------------------


def test_designer_offline_happy_path():
    state = build_course_designer(LLMService(provider="offline")).invoke(
        {"topic": "SQL", "level": "beginner", "weeks": 3}
    )
    assert nodes(state) == ["analyze_brief", "draft_outline", "review_outline", "finalize"]
    assert state["review"]["approved"]
    assert state["stats"]["modules"] == 3


def test_designer_revises_until_approved_with_online_model():
    bad = offline.outline(topic="SQL", level="beginner", weeks=4).model_dump()
    bad["modules"] = bad["modules"][:1]  # far too short for 4 weeks
    good = offline.outline(topic="SQL", level="beginner", weeks=4)
    fake = FakeChatModel(
        structured={
            "CourseOutline": [CourseOutline.model_validate(bad), good],
            "OutlineReview": [
                OutlineReview(approved=True, score=9, issues=[]),
                OutlineReview(approved=True, score=9, issues=[]),
            ],
        }
    )
    llm = LLMService(provider="anthropic", chat_model=fake)
    state = build_course_designer(llm).invoke({"topic": "SQL", "level": "beginner", "weeks": 4})
    assert nodes(state) == [
        "analyze_brief",
        "draft_outline",
        "review_outline",
        "revise_outline",
        "review_outline",
        "finalize",
    ]
    assert state["revisions"] == 1 and state["review"]["approved"]
    assert "Fix every issue" in fake.prompts[2]
    assert llm.calls == 4 and llm.fallbacks == 0


@override_settings(AI_MAX_REVISIONS=1)
def test_designer_stops_at_revision_budget():
    always_bad = OutlineReview(approved=False, score=3, issues=["Too vague"])
    good = offline.outline(topic="SQL", level="beginner", weeks=2)
    fake = FakeChatModel(
        structured={"CourseOutline": [good, good], "OutlineReview": [always_bad, always_bad]}
    )
    state = build_course_designer(LLMService(provider="openai", chat_model=fake)).invoke(
        {"topic": "SQL", "weeks": 2}
    )
    assert nodes(state).count("revise_outline") == 1
    assert not state["review"]["approved"]
    assert "Too vague" in state["review"]["issues"]


def test_provider_failure_falls_back_to_offline_engine():
    llm = LLMService(provider="openai", chat_model=FakeChatModel(fail=True))
    state = build_course_designer(llm).invoke({"topic": "SQL", "weeks": 2})
    assert state["review"]["approved"]
    assert llm.fallbacks >= 1


@override_settings(AI_FALLBACK_ON_ERROR=False)
def test_provider_failure_raises_when_fallback_disabled():
    llm = LLMService(provider="openai", chat_model=FakeChatModel(fail=True))
    with pytest.raises(LLMUnavailable):
        llm.text(system="s", messages=[("user", "hi")], fallback=lambda: "x")


def test_unknown_provider_degrades_to_offline():
    llm = LLMService(provider="mystery")
    assert llm.is_offline and llm.describe()["offline"] is True


# --- Tutor ------------------------------------------------------------------------------


def test_retrieval_ranks_relevant_lesson_first(course):
    chunks = search_course(course.pk, "difference between liveness and readiness probes")
    assert chunks[0].lesson_title == "Health probes"
    assert search_course(course.pk, "the and of") == []


def test_tutor_concept_question_cites_lessons(course, student):
    state = build_tutor(LLMService(provider="offline")).invoke(
        {
            "course_id": course.pk,
            "course_title": course.title,
            "user_id": student.pk,
            "question": "What does a readiness probe do?",
        }
    )
    assert nodes(state) == ["guardrail", "classify_intent", "retrieve_materials", "generate_answer"]
    assert "readiness probe" in state["answer"].lower()
    assert state["citations"][0]["title"] == "Health probes"


def test_tutor_logistics_uses_course_facts(course, student, enrollment, assignment):
    state = build_tutor(LLMService(provider="offline")).invoke(
        {"course_id": course.pk, "user_id": student.pk, "question": "When is the assignment due?"}
    )
    assert "lookup_course_facts" in nodes(state)
    assert assignment.title in state["answer"]


def test_tutor_blocks_dishonest_requests(course, student):
    state = build_tutor(LLMService(provider="offline")).invoke(
        {"course_id": course.pk, "user_id": student.pk, "question": "write my essay for me"}
    )
    assert nodes(state) == ["guardrail", "refuse"]
    assert "can't complete graded work" in state["answer"]


def test_tutor_online_path_uses_history_and_context(course, student):
    fake = FakeChatModel(
        structured={"TutorIntent": [TutorIntent(intent="concept")]},
        texts=["Readiness probes gate traffic [Health probes]."],
    )
    state = build_tutor(LLMService(provider="openai", chat_model=fake)).invoke(
        {
            "course_id": course.pk,
            "course_title": course.title,
            "user_id": student.pk,
            "question": "readiness probe?",
            "history": [
                {"role": "user", "content": "hi"},
                {"role": "assistant", "content": "hello"},
            ],
        }
    )
    assert state["answer"].startswith("Readiness probes gate traffic")
    assert "Health probes" in fake.prompts[-1]


# --- Quiz & grading ------------------------------------------------------------------


def test_quiz_generator_repairs_invalid_online_output():
    content = (
        "Containers share the host kernel which makes them lighter than virtual machines. "
        "A container image is a read-only template that bundles dependencies. "
        "Registries store images that are pulled by tag. "
        "Volumes persist database files across container restarts. "
        "Networks let containers reach each other by service name."
    )
    broken = {
        "title": "Quiz",
        "questions": [{"prompt": "Bad", "choices": ["a", "a"], "correct_index": 0}],
    }
    fake = FakeChatModel(
        structured={
            "KeyConcepts": [{"concepts": ["container image", "registries", "volumes", "networks"]}],
            "QuizDraft": [broken],  # repair call has no queued response → offline fallback
        }
    )
    llm = LLMService(provider="openai", chat_model=fake)
    state = build_quiz_generator(llm).invoke(
        {"lesson_title": "Docker", "content": content, "num_questions": 3}
    )
    assert "repair_questions" in nodes(state)
    assert len(state["draft"]["questions"]) == 3
    assert llm.fallbacks == 1


def test_grading_assistant_calibrates_inconsistent_scores():
    fake = FakeChatModel(
        structured={
            "GradingSuggestion": [
                {
                    "criteria": [
                        {"criterion": "A", "score": 0.5, "comment": "ok"},
                        {"criterion": "B", "score": 0.5, "comment": "ok"},
                    ],
                    "suggested_score": 95,
                    "feedback": "Great",
                }
            ]
        }
    )
    state = build_grading_assistant(LLMService(provider="openai", chat_model=fake)).invoke(
        {
            "assignment_title": "T",
            "description": "D",
            "rubric": "A\nB",
            "max_points": 100,
            "submission": "text",
        }
    )
    assert state["suggestion"]["suggested_score"] == 50.0  # pulled back to rubric evidence
    assert nodes(state) == ["parse_rubric", "evaluate_submission", "calibrate"]


def test_graph_diagrams_render_mermaid():
    diagrams = graph_diagrams()
    assert set(diagrams) == {"course_designer", "tutor", "quiz_generator", "grading_assistant"}
    assert "review_outline" in diagrams["course_designer"]
    assert "graph TD" in diagrams["tutor"]
