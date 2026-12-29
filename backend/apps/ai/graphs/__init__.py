from .course_designer import build_course_designer
from .grading_assistant import build_grading_assistant
from .quiz_generator import build_quiz_generator
from .tutor import build_tutor

GRAPH_BUILDERS = {
    "course_designer": build_course_designer,
    "tutor": build_tutor,
    "quiz_generator": build_quiz_generator,
    "grading_assistant": build_grading_assistant,
}

__all__ = [
    "GRAPH_BUILDERS",
    "build_course_designer",
    "build_grading_assistant",
    "build_quiz_generator",
    "build_tutor",
]
