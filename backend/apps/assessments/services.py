from __future__ import annotations

import logging
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import Assignment, PublishStatus, Quiz, QuizAttempt, Submission

logger = logging.getLogger(__name__)


@transaction.atomic
def submit_assignment(
    *, assignment: Assignment, student, content: str, link: str = ""
) -> Submission:
    if assignment.status != PublishStatus.PUBLISHED:
        raise ValidationError("This assignment is not open for submissions.")
    if assignment.course.active_enrollment_for(student) is None:
        raise PermissionDenied("Enroll in the course to submit work.")
    if not content.strip():
        raise ValidationError({"content": "Submission cannot be empty."})

    submission = Submission.objects.filter(assignment=assignment, student=student).first()
    if submission and submission.status == Submission.Status.GRADED:
        raise ValidationError("This submission has already been graded.")

    if submission:
        submission.content = content
        submission.link = link
        submission.submitted_at = timezone.now()
        submission.save(update_fields=["content", "link", "submitted_at", "updated_at"])
    else:
        submission = Submission.objects.create(
            assignment=assignment, student=student, content=content, link=link
        )

    from apps.notifications.tasks import notify_new_submission

    transaction.on_commit(lambda: notify_new_submission.delay(submission.pk))
    return submission


@transaction.atomic
def grade_submission(*, submission: Submission, grader, score, feedback: str = "") -> Submission:
    if not submission.assignment.course.is_managed_by(grader):
        raise PermissionDenied("Only course staff can grade submissions.")
    score = Decimal(str(score))
    if score < 0 or score > submission.assignment.max_points:
        raise ValidationError(
            {"score": f"Score must be between 0 and {submission.assignment.max_points}."}
        )
    submission.score = score
    submission.feedback = feedback
    submission.status = Submission.Status.GRADED
    submission.graded_by = grader
    submission.graded_at = timezone.now()
    submission.save()

    from apps.notifications.tasks import notify_submission_graded

    transaction.on_commit(lambda: notify_submission_graded.delay(submission.pk))
    return submission


def attempt_quiz(*, quiz: Quiz, student, answers: list[int]) -> tuple[QuizAttempt, list[dict]]:
    if quiz.status != PublishStatus.PUBLISHED:
        raise ValidationError("This quiz is not available.")
    if quiz.course.active_enrollment_for(student) is None and not quiz.course.is_managed_by(
        student
    ):
        raise PermissionDenied("Enroll in the course to take this quiz.")

    questions = list(quiz.questions.all())
    if not questions:
        raise ValidationError("This quiz has no questions.")
    if len(answers) != len(questions):
        raise ValidationError({"answers": f"Expected {len(questions)} answers."})

    review = []
    correct = 0
    for question, answer in zip(questions, answers, strict=True):
        is_correct = answer == question.correct_index
        correct += int(is_correct)
        review.append(
            {
                "question": question.pk,
                "selected": answer,
                "correct_index": question.correct_index,
                "is_correct": is_correct,
                "explanation": question.explanation,
            }
        )

    score = round(correct * 100 / len(questions), 1)
    attempt = QuizAttempt.objects.create(
        quiz=quiz,
        student=student,
        answers=answers,
        correct_count=correct,
        total=len(questions),
        score=score,
        passed=score >= quiz.pass_score,
    )
    logger.info("Quiz %s attempted by %s: %s%%", quiz.pk, student.pk, score)
    return attempt, review
