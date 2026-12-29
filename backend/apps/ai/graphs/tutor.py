"""Course Tutor agent (retrieval-augmented, with guardrails).

START → guardrail ─┬─> refuse → END
                   └─> classify_intent ─┬─> retrieve_materials ──> generate_answer → END
                                        ├─> lookup_course_facts ─┘
                                        └─> smalltalk → END
"""

from __future__ import annotations

from typing import TypedDict

from django.utils import timezone
from langgraph.graph import END, START, StateGraph

from .. import offline
from ..llm import LLMService
from ..retrieval import search_course
from ..schemas import TutorIntent
from .base import Trace, traced

SYSTEM = (
    "You are CourseCore Tutor, a patient teaching assistant for the course '{course}'. "
    "Answer using ONLY the provided course context and facts. If the answer is not in the "
    "context, say so and suggest which lesson to revisit or to ask the instructor. Cite "
    "lessons inline like [Lesson title]. Never complete graded assignments or reveal quiz "
    "answers; instead teach the underlying concept with a fresh example. Be concise "
    "(under 200 words) and encouraging. Use Markdown."
)

INTENT_SYSTEM = (
    "Classify the student's message. 'concept' = a question about course subject matter; "
    "'logistics' = deadlines, grades, submissions, announcements or progress; "
    "'smalltalk' = greetings or thanks."
)


class TutorState(TypedDict, total=False):
    course_id: int
    course_title: str
    user_id: int
    question: str
    history: list[dict]
    allowed: bool
    intent: str
    context: list[dict]
    facts: list[str]
    answer: str
    citations: list[dict]
    trace: Trace


def _course_facts(course_id: int, user_id: int, question: str) -> list[str]:
    from apps.assessments.models import Assignment, PublishStatus, Submission
    from apps.courses.models import Announcement, Enrollment

    q = question.lower()
    facts: list[str] = []
    now = timezone.now()
    want_all = not any(w in q for w in ("announcement", "progress", "grade", "score"))

    if want_all or any(w in q for w in ("due", "deadline", "assignment", "submit", "late")):
        submitted = set(
            Submission.objects.filter(student_id=user_id).values_list("assignment_id", flat=True)
        )
        for a in Assignment.objects.filter(
            course_id=course_id, status=PublishStatus.PUBLISHED
        ).order_by("due_at")[:8]:
            when = f"due {a.due_at:%a %d %b %Y, %H:%M} UTC" if a.due_at else "no due date"
            state = (
                "submitted ✓"
                if a.pk in submitted
                else ("overdue" if a.due_at and a.due_at < now else "not submitted yet")
            )
            facts.append(f"Assignment **{a.title}** — {when} ({state}, {a.max_points} pts)")

    if any(w in q for w in ("grade", "score", "graded", "feedback")):
        for s in Submission.objects.filter(
            student_id=user_id, assignment__course_id=course_id, status=Submission.Status.GRADED
        ).select_related("assignment"):
            facts.append(f"Grade for **{s.assignment.title}**: {s.score}/{s.assignment.max_points}")

    if want_all or "announcement" in q:
        for ann in Announcement.objects.filter(course_id=course_id).order_by("-created_at")[:3]:
            facts.append(f"Announcement ({ann.created_at:%d %b}): **{ann.title}**")

    if want_all or "progress" in q:
        enrollment = Enrollment.objects.filter(course_id=course_id, user_id=user_id).first()
        if enrollment:
            facts.append(f"Your progress: {enrollment.progress:.0f}% of lessons completed")
    return facts


def build_tutor(llm: LLMService):
    @traced("guardrail", "Safety check")
    def guardrail(state: TutorState) -> dict:
        allowed, reason = offline.guardrail(state["question"])
        if allowed:
            return {"allowed": True, "_detail": "Passed"}
        return {"allowed": False, "answer": reason, "citations": [], "_detail": "Blocked"}

    @traced("refuse", "Redirect")
    def refuse(state: TutorState) -> dict:
        return {"_detail": "Explained policy and offered help"}

    @traced("classify_intent", "Classify intent")
    def classify_intent(state: TutorState) -> dict:
        question = state["question"]
        rule_intent = offline.classify_intent(question)
        result = llm.structured(
            TutorIntent,
            system=INTENT_SYSTEM,
            prompt=question,
            fallback=lambda: TutorIntent(intent=rule_intent),
        )
        return {"intent": result.intent, "_detail": result.intent}

    @traced("retrieve_materials", "Search course materials")
    def retrieve_materials(state: TutorState) -> dict:
        chunks = [c.as_dict() for c in search_course(state["course_id"], state["question"])]
        titles = list(dict.fromkeys(c["lesson_title"] for c in chunks))
        return {
            "context": chunks,
            "facts": [],
            "_detail": f"{len(chunks)} passage(s) from {len(titles)} lesson(s)",
        }

    @traced("lookup_course_facts", "Look up course facts")
    def lookup_course_facts(state: TutorState) -> dict:
        facts = _course_facts(state["course_id"], state["user_id"], state["question"])
        return {"context": [], "facts": facts, "_detail": f"{len(facts)} fact(s)"}

    @traced("smalltalk", "Greet")
    def smalltalk(state: TutorState) -> dict:
        return {
            "answer": offline.smalltalk_answer(state.get("course_title", "this course")),
            "citations": [],
        }

    @traced("generate_answer", "Compose answer")
    def generate_answer(state: TutorState) -> dict:
        context = state.get("context") or []
        facts = state.get("facts") or []
        question = state["question"]

        def fallback() -> str:
            if state.get("intent") == "logistics":
                return offline.logistics_answer(question, facts)
            return offline.tutor_answer(question, context)

        context_block = "\n\n".join(
            f"[{c['lesson_title']}] ({c['module_title']})\n{c['text']}" for c in context
        )
        facts_block = "\n".join(f"- {f}" for f in facts)
        history = [
            (m["role"], m["content"]) for m in (state.get("history") or [])[-6:] if m.get("content")
        ]
        prompt = (
            f"Course context:\n{context_block or '(none)'}\n\nCourse facts:\n"
            f"{facts_block or '(none)'}\n\nStudent question: {question}"
        )
        answer = llm.text(
            system=SYSTEM.format(course=state.get("course_title", "this course")),
            messages=[*history, ("user", prompt)],
            fallback=fallback,
        )
        citations = list(
            {
                c["lesson_id"]: {"lesson_id": c["lesson_id"], "title": c["lesson_title"]}
                for c in context
            }.values()
        )
        return {"answer": answer, "citations": citations, "_detail": f"{len(answer.split())} words"}

    def route_guardrail(state: TutorState) -> str:
        return "classify_intent" if state.get("allowed") else "refuse"

    def route_intent(state: TutorState) -> str:
        return {
            "logistics": "lookup_course_facts",
            "smalltalk": "smalltalk",
        }.get(state.get("intent", "concept"), "retrieve_materials")

    graph = StateGraph(TutorState)
    for name, fn in [
        ("guardrail", guardrail),
        ("refuse", refuse),
        ("classify_intent", classify_intent),
        ("retrieve_materials", retrieve_materials),
        ("lookup_course_facts", lookup_course_facts),
        ("smalltalk", smalltalk),
        ("generate_answer", generate_answer),
    ]:
        graph.add_node(name, fn)
    graph.add_edge(START, "guardrail")
    graph.add_conditional_edges(
        "guardrail", route_guardrail, {"classify_intent": "classify_intent", "refuse": "refuse"}
    )
    graph.add_conditional_edges(
        "classify_intent",
        route_intent,
        {
            "retrieve_materials": "retrieve_materials",
            "lookup_course_facts": "lookup_course_facts",
            "smalltalk": "smalltalk",
        },
    )
    graph.add_edge("retrieve_materials", "generate_answer")
    graph.add_edge("lookup_course_facts", "generate_answer")
    graph.add_edge("generate_answer", END)
    graph.add_edge("smalltalk", END)
    graph.add_edge("refuse", END)
    return graph.compile()
