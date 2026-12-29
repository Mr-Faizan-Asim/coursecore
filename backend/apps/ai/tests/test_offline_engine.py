import pytest

from apps.ai import offline
from apps.ai import text as T
from apps.ai.graphs.quiz_generator import validate


@pytest.mark.parametrize("weeks", [1, 2, 4, 8, 12])
@pytest.mark.parametrize("level", ["beginner", "intermediate", "advanced"])
def test_offline_outline_always_passes_review(weeks, level):
    outline = offline.outline(topic="graph databases", level=level, weeks=weeks)
    review = offline.review_outline(outline.model_dump(), weeks=weeks)
    assert review.approved, review.issues
    assert len(outline.modules) == offline.module_count_for(weeks)
    assert outline.title.startswith("Graph databases")


def test_review_flags_problems_and_revise_fixes_them():
    bad = {
        "title": "X",
        "description": "",
        "learning_objectives": ["one"],
        "modules": [
            {"title": "Only", "summary": "", "lessons": [{"title": "Same", "duration_minutes": 5}]},
            {"title": "Two", "summary": "s", "lessons": [{"title": "same"}, {"title": "B"}]},
        ],
    }
    review = offline.review_outline(bad, weeks=6)
    assert not review.approved
    joined = " ".join(review.issues)
    for fragment in (
        "Expected about 6 modules",
        "needs at least 2 lessons",
        "Duplicate",
        "objectives",
    ):
        assert fragment in joined
    fixed = offline.revise_outline(bad, issues=review.issues, topic="X", level="beginner", weeks=6)
    assert offline.review_outline(fixed.model_dump(), weeks=6).approved


def test_quiz_generation_is_valid_and_deterministic():
    content = (
        "Containers share the host kernel which makes them lighter than virtual machines. "
        "A container image is a read-only template that bundles dependencies. "
        "Registries store images that are pulled by tag. "
        "Volumes persist database files across container restarts."
    )
    concepts = offline.concepts(content, k=8)
    first = offline.quiz(title="Docker", content=content, key_concepts=concepts, num_questions=4)
    second = offline.quiz(title="Docker", content=content, key_concepts=concepts, num_questions=4)
    assert first == second
    valid, problems = validate(first.model_dump(), 4)
    assert len(valid) == 4, problems


def test_quiz_validation_catches_problems():
    draft = {
        "questions": [
            {"prompt": "Q", "choices": ["a", "b", "c", "d"], "correct_index": 0},
            {"prompt": "q", "choices": ["a", "b", "c", "d"], "correct_index": 1},  # duplicate
            {"prompt": "Z", "choices": ["a", "a", "c", "d"], "correct_index": 1},
            {"prompt": "", "choices": ["a", "b", "c", "d"], "correct_index": 1},
            {"prompt": "Y", "choices": ["a", "b", "c", "d"], "correct_index": 9},
        ]
    }
    valid, problems = validate(draft, 3)
    assert len(valid) == 1
    assert len(problems) == 5


def test_grading_is_bounded_and_rewards_relevant_detail():
    criteria = offline.parse_rubric(
        "- Multi-stage build (10 pts)\n* Non-root user\n3. Health check"
    )
    assert criteria == ["Multi-stage build", "Non-root user", "Health check"]
    good = offline.grade(
        assignment_title="Dockerfile",
        description="Write a multi-stage Dockerfile",
        criteria=criteria,
        submission=(
            "I used a multi-stage build so the runtime image is small, created a non-root "
            "user and added a health check that curls the health endpoint. "
        )
        * 6,
        max_points=50,
    )
    weak = offline.grade(
        assignment_title="Dockerfile",
        description="Write a multi-stage Dockerfile",
        criteria=criteria,
        submission="I wrote a file.",
        max_points=50,
    )
    assert 0 <= weak.suggested_score < good.suggested_score <= 50
    assert any("Length" in i for i in weak.improvements)
    assert offline.parse_rubric("") == offline.DEFAULT_CRITERIA


@pytest.mark.parametrize(
    ("question", "allowed"),
    [
        ("What is a readiness probe?", True),
        ("Can you do my assignment please", False),
        ("give me the answers to the quiz", False),
        ("how do I hack the grading system", False),
        ("", False),
    ],
)
def test_guardrail(question, allowed):
    assert offline.guardrail(question)[0] is allowed


@pytest.mark.parametrize(
    ("question", "intent"),
    [
        ("hello", "smalltalk"),
        ("When is the assignment due?", "logistics"),
        ("Explain how a deadline scheduler works", "concept"),
        ("What is a Pod?", "concept"),
    ],
)
def test_intent_rules(question, intent):
    assert offline.classify_intent(question) == intent


def test_text_utilities():
    assert T.normalize("Classes") == "class"
    assert T.normalize("dependencies") == "dependency"
    assert T.tokenize("The containers are running") == ["container", "running"]
    assert T.sentences("## Title\n\nFirst one here. Second one here.") == [
        "Title",
        "First one here.",
        "Second one here.",
    ]
    assert "kubernetes" in T.key_phrases("Kubernetes Kubernetes pods kubernetes", k=3)
