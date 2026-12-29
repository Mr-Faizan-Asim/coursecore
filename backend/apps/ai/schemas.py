"""Pydantic schemas for structured LLM output.

The same schemas are produced by the offline engine, so downstream code never
has to care which provider generated a result.
"""

from typing import Literal

from pydantic import BaseModel, Field


class LessonDraft(BaseModel):
    title: str = Field(description="Short, specific lesson title")
    summary: str = Field(description="One or two sentences describing the lesson")
    duration_minutes: int = Field(default=20, ge=5, le=180)
    content: str = Field(default="", description="Lesson body in Markdown")


class ModuleDraft(BaseModel):
    title: str
    summary: str
    lessons: list[LessonDraft] = Field(min_length=1)


class CourseOutline(BaseModel):
    title: str
    description: str = Field(description="Two to four sentence course description")
    learning_objectives: list[str] = Field(description="Measurable learning objectives")
    modules: list[ModuleDraft] = Field(min_length=1)


class OutlineReview(BaseModel):
    approved: bool
    score: int = Field(ge=1, le=10, description="Overall quality, 1-10")
    issues: list[str] = Field(default_factory=list)


class QuizQuestionDraft(BaseModel):
    prompt: str
    choices: list[str] = Field(description="Exactly four answer options")
    correct_index: int = Field(ge=0, le=5)
    explanation: str = ""


class QuizDraft(BaseModel):
    title: str
    questions: list[QuizQuestionDraft]


class KeyConcepts(BaseModel):
    concepts: list[str]


class CriterionScore(BaseModel):
    criterion: str
    score: float = Field(ge=0, le=1, description="Fraction of the criterion achieved (0-1)")
    comment: str


class GradingSuggestion(BaseModel):
    criteria: list[CriterionScore]
    suggested_score: float = Field(ge=0)
    feedback: str
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)


class TutorIntent(BaseModel):
    intent: Literal["concept", "logistics", "smalltalk"]
