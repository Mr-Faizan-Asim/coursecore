"""Entry points that run the LangGraph agents against the database."""

from __future__ import annotations

import logging
from functools import lru_cache

from django.db import transaction
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import notify

from .graphs import GRAPH_BUILDERS
from .llm import LLMService, get_llm
from .models import AIJob, TutorMessage, TutorThread

logger = logging.getLogger(__name__)


# --- Job runners ------------------------------------------------------------------


def _run_course_outline(job: AIJob, llm: LLMService) -> tuple[dict, list]:
    graph = GRAPH_BUILDERS["course_designer"](llm)
    state = graph.invoke(
        {
            "topic": job.input["topic"],
            "level": job.input.get("level", "beginner"),
            "weeks": job.input.get("weeks", 4),
            "audience": job.input.get("audience", ""),
            "goals": job.input.get("goals", ""),
        }
    )
    return (
        {"outline": state["outline"], "review": state.get("review"), "stats": state.get("stats")},
        state.get("trace", []),
    )


def _run_quiz(job: AIJob, llm: LLMService) -> tuple[dict, list]:
    from apps.assessments.models import Question, Quiz
    from apps.courses.models import Lesson

    lesson = Lesson.objects.select_related("module__course").get(pk=job.input["lesson"])
    graph = GRAPH_BUILDERS["quiz_generator"](llm)
    state = graph.invoke(
        {
            "lesson_title": lesson.title,
            "content": f"{lesson.title}\n\n{lesson.content}",
            "num_questions": int(job.input.get("num_questions", 5)),
        }
    )
    draft = state["draft"]
    result: dict = {"quiz": draft, "concepts": state.get("concepts", []), "quiz_id": None}

    if job.input.get("save_as_draft", True) and draft.get("questions"):
        with transaction.atomic():
            quiz = Quiz.objects.create(
                course=lesson.module.course,
                lesson=lesson,
                title=draft.get("title") or f"Quiz: {lesson.title}",
                description=f"AI-generated from “{lesson.title}”. Review before publishing.",
                created_by=job.created_by,
            )
            Question.objects.bulk_create(
                [
                    Question(
                        quiz=quiz,
                        prompt=q["prompt"],
                        choices=q["choices"],
                        correct_index=q["correct_index"],
                        explanation=q.get("explanation", ""),
                        order=i + 1,
                    )
                    for i, q in enumerate(draft["questions"])
                ]
            )
        result["quiz_id"] = quiz.pk
    return result, state.get("trace", [])


def _run_grading(job: AIJob, llm: LLMService) -> tuple[dict, list]:
    from apps.assessments.models import Submission

    submission = Submission.objects.select_related("assignment").get(pk=job.input["submission"])
    assignment = submission.assignment
    graph = GRAPH_BUILDERS["grading_assistant"](llm)
    state = graph.invoke(
        {
            "assignment_title": assignment.title,
            "description": assignment.description,
            "rubric": assignment.rubric,
            "max_points": assignment.max_points,
            "submission": submission.content,
        }
    )
    return {"suggestion": state["suggestion"], "submission": submission.pk}, state.get("trace", [])


RUNNERS = {
    AIJob.Kind.COURSE_OUTLINE: _run_course_outline,
    AIJob.Kind.QUIZ: _run_quiz,
    AIJob.Kind.GRADING: _run_grading,
}


def execute_job(job_id) -> AIJob:
    """Run an AI job to completion, recording result/trace/error. Idempotent."""

    job = AIJob.objects.select_related("created_by").get(pk=job_id)
    if job.status in (AIJob.Status.SUCCEEDED, AIJob.Status.FAILED):
        return job

    llm = get_llm()
    job.status = AIJob.Status.RUNNING
    job.started_at = timezone.now()
    job.provider = llm.describe()["model"]
    job.save(update_fields=["status", "started_at", "provider", "updated_at"])

    try:
        result, trace = RUNNERS[job.kind](job, llm)
        job.result = result
        job.trace = trace
        job.status = AIJob.Status.SUCCEEDED
        logger.info("AI job %s (%s) succeeded", job.pk, job.kind)
    except Exception as exc:
        logger.exception("AI job %s (%s) failed", job.pk, job.kind)
        job.status = AIJob.Status.FAILED
        job.error = f"{exc.__class__.__name__}: {exc}"[:2000]
    job.finished_at = timezone.now()
    job.save()

    outcome = "ready" if job.status == AIJob.Status.SUCCEEDED else "failed"
    notify(
        [job.created_by],
        kind=Notification.Kind.AI_JOB,
        title=f"{job.get_kind_display()} {outcome}",
        body=job.error[:300] if job.error else "Open AI Studio to review the result.",
        url=f"/ai-studio?job={job.pk}",
    )
    return job


# --- Tutor ----------------------------------------------------------------------------


def tutor_reply(thread: TutorThread, question: str) -> TutorMessage:
    """Persist the question, run the tutor graph and persist its answer.

    Deliberately not wrapped in one transaction: the LLM call can take seconds
    and must not hold a database transaction open.
    """

    history = [
        {"role": m.role, "content": m.content}
        for m in thread.messages.order_by("-created_at", "-id")[:6][::-1]
    ]
    TutorMessage.objects.create(thread=thread, role=TutorMessage.Role.USER, content=question)

    try:
        graph = GRAPH_BUILDERS["tutor"](get_llm())
        state = graph.invoke(
            {
                "course_id": thread.course_id,
                "course_title": thread.course.title,
                "user_id": thread.user_id,
                "question": question,
                "history": history,
            }
        )
    except Exception:
        logger.exception("Tutor graph failed for thread %s", thread.pk)
        state = {
            "answer": "Sorry — the tutor ran into a problem. Please try again in a moment.",
            "allowed": True,
            "intent": "error",
        }
    reply = TutorMessage.objects.create(
        thread=thread,
        role=TutorMessage.Role.ASSISTANT,
        content=state.get("answer") or "Sorry — I couldn't produce an answer.",
        citations=state.get("citations", []),
        trace=state.get("trace", []),
        intent=state.get("intent", "blocked" if not state.get("allowed") else ""),
    )
    if thread.title == "New conversation":
        thread.title = question[:80] + ("…" if len(question) > 80 else "")
    thread.save(update_fields=["title", "updated_at"])
    return reply


# --- Introspection ----------------------------------------------------------------


@lru_cache(maxsize=1)
def graph_diagrams() -> dict[str, str]:
    """Mermaid source for every agent graph (rendered in docs and AI Studio)."""

    llm = LLMService(provider="offline")
    return {name: build(llm).get_graph().draw_mermaid() for name, build in GRAPH_BUILDERS.items()}
