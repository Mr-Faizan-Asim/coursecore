"""Course Designer agent.

    START → analyze_brief → draft_outline → review_outline ─┬─> finalize → END
                                   ▲                         │ (issues & budget left)
                                   └──── revise_outline ◀────┘

``review_outline`` always runs deterministic quality rules and, with an online
provider, an LLM critique as well. The draft is revised until it passes or the
revision budget (``AI_MAX_REVISIONS``) is spent.
"""

from __future__ import annotations

import json
from typing import TypedDict

from django.conf import settings
from langgraph.graph import END, START, StateGraph

from .. import offline
from ..llm import LLMService
from ..schemas import CourseOutline, OutlineReview
from .base import Trace, traced

SYSTEM = (
    "You are a senior instructional designer. You create rigorous, practical course "
    "outlines with measurable learning objectives (Bloom's taxonomy verbs matched to the "
    "level), a logical progression from foundations to a capstone, 2-4 lessons per module "
    "and realistic durations. Each lesson's `content` is concise Markdown (60-120 words) "
    "with the sections '## Overview', '## Key ideas' (bullets) and '## Try it'."
)

REVIEW_SYSTEM = (
    "You are a strict curriculum reviewer. Approve only outlines that are coherent, "
    "well sequenced, appropriately scoped for the stated level and duration, and free of "
    "duplicated or vague lessons. List concrete, actionable issues."
)


class DesignerState(TypedDict, total=False):
    topic: str
    level: str
    weeks: int
    audience: str
    goals: str
    brief: str
    outline: dict
    review: dict
    revisions: int
    stats: dict
    trace: Trace


def build_course_designer(llm: LLMService):
    max_revisions = settings.AI_MAX_REVISIONS

    @traced("analyze_brief", "Analyse brief")
    def analyze_brief(state: DesignerState) -> dict:
        level = state.get("level") if state.get("level") in offline.LEVEL_VERBS else "beginner"
        weeks = max(1, min(12, int(state.get("weeks") or 4)))
        brief = (
            f"Topic: {state['topic'].strip()}\nLevel: {level}\nDuration: {weeks} weeks "
            f"(target ≈{offline.module_count_for(weeks)} modules)\n"
            f"Audience: {state.get('audience') or 'general learners'}\n"
            f"Goals: {state.get('goals') or 'not specified'}"
        )
        return {
            "level": level,
            "weeks": weeks,
            "brief": brief,
            "revisions": 0,
            "_detail": (
                f"{level.title()} course, {weeks} weeks, "
                f"about {offline.module_count_for(weeks)} modules"
            ),
        }

    @traced("draft_outline", "Draft outline")
    def draft_outline(state: DesignerState) -> dict:
        result = llm.structured(
            CourseOutline,
            system=SYSTEM,
            prompt=f"Design a course outline for this brief:\n\n{state['brief']}",
            fallback=lambda: offline.outline(
                topic=state["topic"],
                level=state["level"],
                weeks=state["weeks"],
                audience=state.get("audience", ""),
                goals=state.get("goals", ""),
            ),
        )
        n_lessons = sum(len(m.lessons) for m in result.modules)
        return {
            "outline": result.model_dump(),
            "_detail": f"{len(result.modules)} modules, {n_lessons} lessons",
        }

    @traced("review_outline", "Quality review")
    def review_outline(state: DesignerState) -> dict:
        rules = offline.review_outline(state["outline"], weeks=state["weeks"])
        issues = list(rules.issues)
        score = rules.score
        if not llm.is_offline:
            critique = llm.structured(
                OutlineReview,
                system=REVIEW_SYSTEM,
                prompt=(
                    f"Brief:\n{state['brief']}\n\nOutline JSON:\n"
                    f"{json.dumps(state['outline'])[:12000]}"
                ),
                fallback=lambda: rules,
            )
            issues.extend(i for i in critique.issues if i not in issues)
            score = min(score, critique.score)
            approved = rules.approved and critique.approved
        else:
            approved = rules.approved
        review = {"approved": approved, "score": score, "issues": issues}
        detail = "Approved" if approved else f"{len(issues)} issue(s) found"
        return {"review": review, "_detail": f"{detail}, score {score}/10"}

    @traced("revise_outline", "Revise outline")
    def revise_outline(state: DesignerState) -> dict:
        issues = state["review"]["issues"]
        result = llm.structured(
            CourseOutline,
            system=SYSTEM,
            prompt=(
                f"Brief:\n{state['brief']}\n\nCurrent outline JSON:\n"
                f"{json.dumps(state['outline'])[:12000]}\n\nFix every issue below and return "
                f"the complete improved outline:\n- " + "\n- ".join(issues)
            ),
            fallback=lambda: offline.revise_outline(
                state["outline"],
                issues=issues,
                topic=state["topic"],
                level=state["level"],
                weeks=state["weeks"],
            ),
        )
        revisions = state.get("revisions", 0) + 1
        return {
            "outline": result.model_dump(),
            "revisions": revisions,
            "_detail": f"Revision {revisions}: addressed {len(issues)} issue(s)",
        }

    @traced("finalize", "Finalise")
    def finalize(state: DesignerState) -> dict:
        modules = state["outline"]["modules"]
        lessons = [lesson for m in modules for lesson in m["lessons"]]
        minutes = sum(int(lesson.get("duration_minutes") or 0) for lesson in lessons)
        stats = {
            "modules": len(modules),
            "lessons": len(lessons),
            "total_minutes": minutes,
            "revisions": state.get("revisions", 0),
            "score": state.get("review", {}).get("score"),
        }
        return {
            "stats": stats,
            "_detail": f"{len(lessons)} lessons, {round(minutes / 60, 1)} hours",
        }

    def route_after_review(state: DesignerState) -> str:
        if state["review"]["approved"] or state.get("revisions", 0) >= max_revisions:
            return "finalize"
        return "revise"

    graph = StateGraph(DesignerState)
    graph.add_node("analyze_brief", analyze_brief)
    graph.add_node("draft_outline", draft_outline)
    graph.add_node("review_outline", review_outline)
    graph.add_node("revise_outline", revise_outline)
    graph.add_node("finalize", finalize)
    graph.add_edge(START, "analyze_brief")
    graph.add_edge("analyze_brief", "draft_outline")
    graph.add_edge("draft_outline", "review_outline")
    graph.add_conditional_edges(
        "review_outline", route_after_review, {"revise": "revise_outline", "finalize": "finalize"}
    )
    graph.add_edge("revise_outline", "review_outline")
    graph.add_edge("finalize", END)
    return graph.compile()
