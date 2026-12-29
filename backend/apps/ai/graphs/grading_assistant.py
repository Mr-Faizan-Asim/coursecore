"""Grading Assistant agent.

    START → parse_rubric → evaluate_submission → calibrate → END

The assistant only *suggests* a score and feedback; an instructor always
reviews and releases the grade.
"""

from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .. import offline
from ..llm import LLMService
from ..schemas import GradingSuggestion
from .base import Trace, traced

SYSTEM = (
    "You are a fair, specific and encouraging grading assistant. Score the submission "
    "against each rubric criterion as a fraction from 0 to 1, justify each score in one "
    "sentence referencing the submission, then write 3-5 sentences of constructive "
    "feedback addressed to the student. Do not invent content the student did not write."
)


class GradingState(TypedDict, total=False):
    assignment_title: str
    description: str
    rubric: str
    max_points: int
    submission: str
    criteria: list[str]
    suggestion: dict
    trace: Trace


def build_grading_assistant(llm: LLMService):
    @traced("parse_rubric", "Parse rubric")
    def parse_rubric(state: GradingState) -> dict:
        criteria = offline.parse_rubric(state.get("rubric", ""))
        return {"criteria": criteria, "_detail": f"{len(criteria)} criteria"}

    @traced("evaluate_submission", "Evaluate submission")
    def evaluate_submission(state: GradingState) -> dict:
        result = llm.structured(
            GradingSuggestion,
            system=SYSTEM,
            prompt=(
                f"Assignment: {state['assignment_title']}\n"
                f"Brief:\n{state['description'][:4000]}\n\n"
                "Rubric criteria:\n- " + "\n- ".join(state["criteria"]) + "\n\n"
                f"Maximum points: {state['max_points']}\n\n"
                f"Submission:\n{state['submission'][:12000]}"
            ),
            fallback=lambda: offline.grade(
                assignment_title=state["assignment_title"],
                description=state["description"],
                criteria=state["criteria"],
                submission=state["submission"],
                max_points=state["max_points"],
            ),
        )
        return {
            "suggestion": result.model_dump(),
            "_detail": f"{len(result.criteria)} criteria scored",
        }

    @traced("calibrate", "Calibrate score")
    def calibrate(state: GradingState) -> dict:
        suggestion = dict(state["suggestion"])
        max_points = state["max_points"]
        criteria = suggestion.get("criteria") or []
        for c in criteria:
            c["score"] = max(0.0, min(1.0, float(c.get("score", 0))))
        rubric_score = (
            sum(c["score"] for c in criteria) / len(criteria) * max_points if criteria else 0
        )
        proposed = float(suggestion.get("suggested_score") or rubric_score)
        # Keep the headline score consistent with the per-criterion evidence (±10%).
        tolerance = 0.1 * max_points
        if abs(proposed - rubric_score) > tolerance:
            proposed = rubric_score
        suggestion["suggested_score"] = round(max(0.0, min(max_points, proposed)) * 2) / 2
        suggestion["max_points"] = max_points
        return {
            "suggestion": suggestion,
            "_detail": f"{suggestion['suggested_score']} / {max_points}",
        }

    graph = StateGraph(GradingState)
    graph.add_node("parse_rubric", parse_rubric)
    graph.add_node("evaluate_submission", evaluate_submission)
    graph.add_node("calibrate", calibrate)
    graph.add_edge(START, "parse_rubric")
    graph.add_edge("parse_rubric", "evaluate_submission")
    graph.add_edge("evaluate_submission", "calibrate")
    graph.add_edge("calibrate", END)
    return graph.compile()
