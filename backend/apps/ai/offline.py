"""Deterministic "offline" engine.

Used when ``AI_PROVIDER=offline`` (the default) and as a safety net when an
online provider fails. Everything here is pure Python: template-driven course
design, rule-based outline review, extractive quiz generation from lesson text,
rubric-keyword grading suggestions and extractive tutoring answers.

Output is stable for the same input (no randomness), which makes the agents
fully testable in CI.
"""

from __future__ import annotations

import re
import zlib

from . import text as T
from .schemas import (
    CourseOutline,
    CriterionScore,
    GradingSuggestion,
    LessonDraft,
    ModuleDraft,
    OutlineReview,
    QuizDraft,
    QuizQuestionDraft,
)

# --- Course design ----------------------------------------------------------------

LEVEL_VERBS = {
    "beginner": ["Explain", "Use", "Recognise", "Build", "Describe"],
    "intermediate": ["Apply", "Implement", "Troubleshoot", "Build", "Compare"],
    "advanced": ["Evaluate", "Optimise", "Critique", "Design", "Architect"],
}
LEVEL_MINUTES = {"beginner": 15, "intermediate": 20, "advanced": 25}

PHASES: list[tuple[str, str, list[tuple[str, str]]]] = [
    (
        "Foundations of {topic}",
        "Build a working mental model of {topic}: what it is, why it matters and the "
        "vocabulary used throughout the course.",
        [
            ("What is {topic}?", "Define {topic} and see where it fits in the bigger picture."),
            ("Key terminology", "Learn the essential vocabulary you will use with {topic}."),
            (
                "Setting up your toolkit",
                "Prepare the tools and resources needed to practise {topic}.",
            ),
        ],
    ),
    (
        "Core concepts",
        "Study the building blocks of {topic} and how they combine.",
        [
            ("The building blocks of {topic}", "Explore the fundamental parts of {topic}."),
            ("How the pieces fit together", "Connect the core ideas into one coherent picture."),
            ("Common patterns", "Recognise the patterns practitioners reach for most often."),
        ],
    ),
    (
        "Hands-on practice",
        "Turn knowledge into skill through guided, practical exercises.",
        [
            ("Guided walkthrough", "Follow a complete worked example step by step."),
            ("Your first {topic} project", "Build something small but real with {topic}."),
            ("Debugging and troubleshooting", "Diagnose and fix the most common mistakes."),
        ],
    ),
    (
        "Applying {topic} in the real world",
        "See how {topic} is used under real constraints, with real teams.",
        [
            ("Case study", "Analyse how an organisation applied {topic} to a real problem."),
            ("Working with real constraints", "Handle messy inputs, deadlines and trade-offs."),
            ("Collaboration and workflow", "Use {topic} effectively as part of a team."),
        ],
    ),
    (
        "Going deeper",
        "Push beyond the basics with advanced techniques and design trade-offs.",
        [
            ("Advanced techniques", "Learn techniques experienced practitioners rely on."),
            ("Performance and scale", "Make {topic} solutions faster and more robust."),
            ("Design trade-offs", "Weigh competing approaches and justify your choices."),
        ],
    ),
    (
        "Quality and best practices",
        "Make your work reliable, secure and maintainable.",
        [
            ("Testing and validation", "Verify that your {topic} work does what you intend."),
            ("Reliability and security", "Avoid the failure modes that hurt users."),
            ("Maintainability", "Keep your work understandable for future you and others."),
        ],
    ),
    (
        "Capstone project",
        "Bring everything together in an end-to-end project you can show others.",
        [
            ("Planning your capstone", "Scope a project that exercises the whole course."),
            ("Building the capstone", "Implement your project with checkpoints and feedback."),
            ("Presenting and reflecting", "Share your work and reflect on what you learned."),
        ],
    ),
    (
        "Review and next steps",
        "Consolidate what you learned and plan your continued growth.",
        [
            ("Course recap", "Review the most important ideas from every module."),
            ("Where to go next", "Choose a learning path to keep developing with {topic}."),
        ],
    ),
]


def module_count_for(weeks: int) -> int:
    return max(2, min(8, weeks))


def _pick_phases(n: int) -> list[int]:
    if n >= len(PHASES):
        return list(range(len(PHASES)))
    middle = list(range(1, len(PHASES) - 2))  # skip foundations + capstone + review
    picked = [0, *middle[: max(0, n - 2)]]
    picked.append(6 if n >= 3 else 1)  # capstone, or core concepts for 2-module courses
    return picked[:n]


def _lesson_markdown(topic: str, title: str, summary: str, level: str, idx: int) -> str:
    verb = LEVEL_VERBS[level][idx % len(LEVEL_VERBS[level])].lower()
    return (
        f"## Overview\n\n{summary} By the end of this lesson you will be able to {verb} "
        f"the ideas behind *{title.lower()}* in the context of {topic}.\n\n"
        f"## Key ideas\n\n"
        f"- Start from the problem {topic} solves, then look at the solution.\n"
        f"- Name each concept precisely; shared vocabulary makes collaboration easier.\n"
        f"- Practise with small, concrete examples before generalising.\n\n"
        f"## Try it\n\nSpend 10 minutes applying today's idea to a small example of your own. "
        f"Write down one thing that surprised you.\n\n"
        f"## Check your understanding\n\n"
        f"- How would you explain {title.lower()} to a colleague in two sentences?\n"
        f"- What is one mistake you now know to avoid?\n"
    )


def outline(
    *, topic: str, level: str, weeks: int, audience: str = "", goals: str = ""
) -> CourseOutline:
    topic = topic.strip().rstrip(".") or "the subject"
    level = level if level in LEVEL_VERBS else "beginner"
    n_modules = module_count_for(weeks)
    base_minutes = LEVEL_MINUTES[level]
    modules: list[ModuleDraft] = []
    seen_titles: set[str] = set()
    lesson_idx = 0

    for phase_idx in _pick_phases(n_modules):
        m_title, m_summary, lessons = PHASES[phase_idx]
        drafts = []
        for l_title, l_summary in lessons:
            title = l_title.format(topic=topic)
            if title.lower() in seen_titles:
                title = f"{title} ({m_title.format(topic=topic)})"
            seen_titles.add(title.lower())
            summary = l_summary.format(topic=topic)
            drafts.append(
                LessonDraft(
                    title=title,
                    summary=summary,
                    duration_minutes=base_minutes + 5 * (lesson_idx % 3),
                    content=_lesson_markdown(topic, title, summary, level, lesson_idx),
                )
            )
            lesson_idx += 1
        modules.append(
            ModuleDraft(
                title=m_title.format(topic=topic),
                summary=m_summary.format(topic=topic),
                lessons=drafts,
            )
        )

    verbs = LEVEL_VERBS[level]
    objectives = [
        f"{verbs[0]} the core concepts and vocabulary of {topic}",
        f"{verbs[1]} the main techniques of {topic} in realistic situations",
        f"{verbs[2]} common mistakes in {topic} and how to avoid them",
        f"{verbs[3]} a complete project that demonstrates your {topic} skills",
    ]
    if goals.strip():
        objectives.insert(0, goals.strip().rstrip(".")[:160])

    who = audience.strip() or f"{level} learners"
    description = (
        f"A {weeks}-week, {level}-level course on {topic} designed for {who}. "
        f"It moves from foundations to hands-on practice and finishes with a capstone "
        f"project, so learners leave with both understanding and something to show."
    )
    return CourseOutline(
        title=f"{topic[:1].upper()}{topic[1:]}",
        description=description,
        learning_objectives=objectives,
        modules=modules,
    )


def review_outline(data: dict, *, weeks: int) -> OutlineReview:
    """Rule-based quality gate applied to every outline (online or offline)."""

    issues: list[str] = []
    modules = data.get("modules") or []
    expected = module_count_for(weeks)
    if abs(len(modules) - expected) > 1:
        issues.append(f"Expected about {expected} modules for {weeks} weeks, found {len(modules)}.")
    titles: list[str] = []
    total_minutes = 0
    for module in modules:
        lessons = module.get("lessons") or []
        if len(lessons) < 2:
            issues.append(f"Module '{module.get('title', '?')}' needs at least 2 lessons.")
        if not (module.get("summary") or "").strip():
            issues.append(f"Module '{module.get('title', '?')}' is missing a summary.")
        for lesson in lessons:
            titles.append((lesson.get("title") or "").strip().lower())
            total_minutes += int(lesson.get("duration_minutes") or 0)
    duplicates = sorted({t for t in titles if t and titles.count(t) > 1})
    if duplicates:
        issues.append(f"Duplicate lesson titles: {', '.join(duplicates)}.")
    if len(data.get("learning_objectives") or []) < 3:
        issues.append("Provide at least 3 learning objectives.")
    if total_minutes < weeks * 30:
        issues.append(f"Total study time ({total_minutes} min) is light for {weeks} weeks.")

    score = max(1, 10 - 2 * len(issues))
    return OutlineReview(approved=not issues, score=score, issues=issues)


def revise_outline(
    data: dict, *, issues: list[str], topic: str, level: str, weeks: int
) -> CourseOutline:
    """Repair an outline so it satisfies :func:`review_outline`."""

    template = outline(topic=topic, level=level, weeks=weeks)
    modules = [dict(m) for m in (data.get("modules") or [])]
    expected = module_count_for(weeks)

    # Too few modules: borrow from the template; too many: merge the tail.
    while len(modules) < expected - 1:
        modules.append(template.modules[min(len(modules), len(template.modules) - 1)].model_dump())
    while len(modules) > expected + 1:
        tail = modules.pop()
        modules[-1]["lessons"] = (modules[-1].get("lessons") or []) + (tail.get("lessons") or [])

    seen: set[str] = set()
    for i, module in enumerate(modules):
        module.setdefault("title", f"Module {i + 1}")
        if not (module.get("summary") or "").strip():
            module["summary"] = f"Key ideas and practice for {module['title'].lower()}."
        lessons = [dict(lesson) for lesson in (module.get("lessons") or [])]
        filler = template.modules[i % len(template.modules)].lessons
        j = 0
        while len(lessons) < 2:
            lessons.append(filler[j % len(filler)].model_dump())
            j += 1
        for lesson in lessons:
            title = (lesson.get("title") or "Lesson").strip()
            if title.lower() in seen:
                title = f"{title} — part {i + 1}"
            seen.add(title.lower())
            lesson["title"] = title
            lesson["duration_minutes"] = max(int(lesson.get("duration_minutes") or 0), 15)
            lesson.setdefault("summary", "")
        module["lessons"] = lessons

    total = sum(lesson["duration_minutes"] for m in modules for lesson in m["lessons"])
    if total < weeks * 30:
        bump = int((weeks * 30 - total) / max(1, sum(len(m["lessons"]) for m in modules))) + 1
        for m in modules:
            for lesson in m["lessons"]:
                lesson["duration_minutes"] = min(180, lesson["duration_minutes"] + bump)

    objectives = list(data.get("learning_objectives") or [])
    for extra in template.learning_objectives:
        if len(objectives) >= 3:
            break
        if extra not in objectives:
            objectives.append(extra)

    return CourseOutline(
        title=data.get("title") or template.title,
        description=data.get("description") or template.description,
        learning_objectives=objectives,
        modules=[ModuleDraft.model_validate(m) for m in modules],
    )


# --- Quiz generation ----------------------------------------------------------------

GENERIC_DISTRACTORS = [
    "an unrelated configuration detail",
    "a deprecated legacy approach",
    "a purely cosmetic choice",
    "a networking protocol",
    "a database migration",
    "a user-interface theme",
]


def _stable_index(seed: str, modulo: int) -> int:
    return zlib.crc32(seed.encode("utf-8")) % modulo


def concepts(content: str, k: int = 10) -> list[str]:
    return T.key_phrases(content, k=k)


def _blank_out(sentence: str, concept: str) -> str | None:
    pattern = re.compile(rf"\b{re.escape(concept)}\w*", re.IGNORECASE)
    if not pattern.search(sentence):
        return None
    return pattern.sub("_____", sentence, count=1)


def quiz(*, title: str, content: str, key_concepts: list[str], num_questions: int) -> QuizDraft:
    sentences = [s for s in T.sentences(content) if len(s.split()) >= 6]
    pool = [c for c in key_concepts if c]
    questions: list[QuizQuestionDraft] = []
    used_sentences: set[str] = set()

    for concept in pool:
        if len(questions) >= num_questions:
            break
        sentence = next(
            (s for s in sentences if s not in used_sentences and _blank_out(s, concept)), None
        )
        if not sentence:
            continue
        used_sentences.add(sentence)
        distractors = [c for c in pool if c != concept and c not in sentence.lower()][:3]
        distractors += [d for d in GENERIC_DISTRACTORS if d not in distractors][
            : 3 - len(distractors)
        ]
        choices = distractors[:3]
        correct = _stable_index(sentence, 4)
        choices.insert(correct, concept)
        questions.append(
            QuizQuestionDraft(
                prompt=f'Fill in the blank: "{_blank_out(sentence, concept)}"',
                choices=choices,
                correct_index=correct,
                explanation=f'The lesson states: "{sentence}"',
            )
        )

    # Not enough sentence-based questions: ask which concept the lesson covers.
    filler_concepts = [c for c in pool if not any(c in q.explanation.lower() for q in questions)]
    for concept in filler_concepts:
        if len(questions) >= num_questions:
            break
        distractors = GENERIC_DISTRACTORS[len(questions) % 3 : len(questions) % 3 + 3]
        correct = _stable_index(concept + title, 4)
        choices = list(distractors)
        choices.insert(correct, concept)
        questions.append(
            QuizQuestionDraft(
                prompt=f"Which of the following is a key concept in “{title}”?",
                choices=choices,
                correct_index=correct,
                explanation=f"“{concept}” is one of the central ideas discussed in this lesson.",
            )
        )
    return QuizDraft(title=f"Quiz: {title}", questions=questions[:num_questions])


# --- Grading assistance -------------------------------------------------------------

DEFAULT_CRITERIA = ["Completeness", "Accuracy", "Clarity of explanation", "Use of evidence"]


def parse_rubric(rubric: str) -> list[str]:
    criteria = []
    for line in (rubric or "").splitlines():
        line = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip()
        line = re.sub(r"\(\s*\d+\s*(?:pts?|points?|%)\s*\)$", "", line, flags=re.I).strip()
        if len(line) > 2:
            criteria.append(line[:200])
    return criteria or list(DEFAULT_CRITERIA)


def grade(
    *,
    assignment_title: str,
    description: str,
    criteria: list[str],
    submission: str,
    max_points: int,
) -> GradingSuggestion:
    sub_terms = set(T.tokenize(submission))
    word_count = len(submission.split())
    length_factor = min(1.0, word_count / 250)
    task_terms = set(T.tokenize(description)) | set(T.tokenize(assignment_title))

    results: list[CriterionScore] = []
    for criterion in criteria:
        crit_terms = set(T.tokenize(criterion)) | task_terms
        coverage = len(crit_terms & sub_terms) / len(crit_terms) if crit_terms else 0.5
        fraction = round(min(1.0, 0.35 + 0.4 * coverage + 0.25 * length_factor), 2)
        if fraction >= 0.8:
            comment = f"Strong: the submission addresses “{criterion}” convincingly."
        elif fraction >= 0.6:
            comment = f"Solid, but “{criterion}” could be developed with more specific detail."
        else:
            comment = f"Needs attention: “{criterion}” is only partially addressed."
        results.append(CriterionScore(criterion=criterion, score=fraction, comment=comment))

    mean = sum(r.score for r in results) / len(results)
    suggested = round(mean * max_points * 2) / 2
    ranked = sorted(results, key=lambda r: r.score, reverse=True)
    strengths = [r.criterion for r in ranked if r.score >= 0.7][:3]
    improvements = [r.criterion for r in reversed(ranked) if r.score < 0.8][:3]
    if word_count < 80:
        improvements.insert(0, "Length — expand the answer with reasoning and examples")

    feedback_parts = [f"Thank you for your submission for “{assignment_title}”."]
    if strengths:
        feedback_parts.append("Strengths: " + ", ".join(strengths) + ".")
    if improvements:
        feedback_parts.append("To improve: " + "; ".join(improvements) + ".")
    feedback_parts.append(
        "Next time, tie each claim back to the assignment brief and support it "
        "with a concrete example."
    )
    return GradingSuggestion(
        criteria=results,
        suggested_score=min(float(max_points), suggested),
        feedback=" ".join(feedback_parts),
        strengths=strengths,
        improvements=improvements[:3],
    )


# --- Tutoring -------------------------------------------------------------------------

LOGISTICS_HINTS = (
    "due",
    "deadline",
    "when",
    "submit",
    "submission",
    "grade",
    "graded",
    "score",
    "assignment",
    "homework",
    "announcement",
    "exam",
    "schedule",
    "progress",
    "quiz date",
    "late",
)
SMALLTALK = re.compile(
    r"^\s*(hi|hello|hey|thanks|thank you|good (morning|afternoon|evening))\b", re.I
)


def classify_intent(question: str) -> str:
    q = question.lower()
    if SMALLTALK.match(q) and len(q.split()) <= 6:
        return "smalltalk"
    if any(h in q for h in LOGISTICS_HINTS) and not q.startswith(
        ("what is", "explain", "how does")
    ):
        return "logistics"
    return "concept"


DISHONESTY = re.compile(
    r"\b(do|write|complete|solve|finish)\s+(my|the)\s+(assignment|homework|essay|exam|quiz|test)\b"
    r"|\b(give|tell|send)\s+me\s+(the\s+)?(answers?|solutions?)\b"
    r"|\banswers?\s+(to|for)\s+(the\s+)?(quiz|exam|test)\b",
    re.I,
)
UNSAFE = re.compile(r"\b(hack|exploit|bypass)\b.*\b(grade|grading|system|login)\b", re.I)


def guardrail(question: str) -> tuple[bool, str]:
    if not question.strip():
        return False, "Please type a question."
    if len(question) > 4000:
        return False, "That message is too long — please ask a shorter, focused question."
    if DISHONESTY.search(question):
        return (
            False,
            "I can't complete graded work for you, but I'm happy to explain the concepts, "
            "walk through a similar example, or review your reasoning step by step.",
        )
    if UNSAFE.search(question):
        return (
            False,
            "I can't help with that. Let's keep the focus on learning the course material.",
        )
    return True, ""


def tutor_answer(question: str, chunks: list[dict]) -> str:
    if not chunks:
        return (
            "I couldn't find anything about that in this course's lessons yet. "
            "Try rephrasing with key terms from the lesson, or ask your instructor."
        )
    q_terms = set(T.tokenize(question))
    candidates: list[tuple[float, str]] = []
    for chunk in chunks:
        for sentence in T.sentences(chunk["text"]):
            if len(sentence.split()) < 5:
                continue
            candidates.append((T.overlap_score(q_terms, sentence), sentence))
    candidates.sort(key=lambda c: -c[0])
    picked: list[str] = []
    for score, sentence in candidates:
        if score <= 0 and picked:
            break
        if sentence not in picked:
            picked.append(sentence)
        if len(picked) == 3:
            break
    titles = list(dict.fromkeys(c["lesson_title"] for c in chunks))[:2]
    body = " ".join(picked) if picked else chunks[0]["text"][:400]
    return (
        f"Here's what the course materials say:\n\n{body}\n\n"
        f"For more detail, revisit **{'** and **'.join(titles)}**."
    )


def logistics_answer(question: str, facts: list[str]) -> str:
    if not facts:
        return "I don't see any upcoming deadlines or announcements for this course right now."
    return "Here's what I found for this course:\n\n" + "\n".join(f"- {f}" for f in facts)


def smalltalk_answer(course_title: str) -> str:
    return (
        f"Hi! I'm your CourseCore tutor for **{course_title}**. Ask me about any concept from "
        f"the lessons, or about deadlines and announcements."
    )
