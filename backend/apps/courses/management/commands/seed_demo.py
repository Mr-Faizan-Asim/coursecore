"""Populate the database with a realistic demo dataset.

    python manage.py seed_demo            # idempotent: skips if demo data exists
    python manage.py seed_demo --reset    # wipe demo data and recreate it

All demo accounts share the password printed at the end. The command refuses to
run when DEBUG is off unless ``--force`` is given.
"""

import random
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.assessments.models import (
    Assignment,
    PublishStatus,
    Question,
    Quiz,
    QuizAttempt,
    Submission,
)
from apps.core.utils import unique_slug
from apps.courses.models import (
    Announcement,
    Category,
    Course,
    Enrollment,
    Lesson,
    LessonProgress,
    Module,
)
from apps.courses.services import recompute_progress
from apps.notifications.tasks import fan_out_announcement

from ..demo_content import (
    ANNOUNCEMENTS,
    CATEGORIES,
    COURSES,
    INSTRUCTORS,
    SAMPLE_SUBMISSION,
    STUDENTS,
)

DEMO_PASSWORD = "LearnTeach!2026"
DEMO_DOMAIN = "@coursecore.dev"
ADMIN_EMAIL = f"admin{DEMO_DOMAIN}"


class Command(BaseCommand):
    help = "Load demo users, courses, enrollments, assessments and notifications."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete demo data first")
        parser.add_argument("--force", action="store_true", help="Allow when DEBUG is off")

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError(
                "Refusing to seed demo data with DEBUG off. Pass --force to override."
            )

        if options["reset"]:
            self._reset()
        elif User.objects.filter(email=ADMIN_EMAIL).exists():
            self.stdout.write(
                self.style.WARNING("Demo data already present — use --reset to rebuild.")
            )
            return

        self.rng = random.Random(2026)
        self.now = timezone.now()
        with transaction.atomic():
            users = self._users()
            categories = self._categories()
            courses = [self._course(spec, users, categories) for spec in COURSES]
            for course, spec in zip(courses, COURSES, strict=True):
                if course.status == Course.Status.PUBLISHED:
                    self._activity(course, spec, users)
        self._summary()

    # ------------------------------------------------------------------------------

    def _reset(self):
        demo_users = User.objects.filter(email__endswith=DEMO_DOMAIN)
        Course.objects.filter(owner__in=demo_users).delete()
        deleted, _ = demo_users.delete()
        Category.objects.filter(name__in=[c[0] for c in CATEGORIES], courses__isnull=True).delete()
        self.stdout.write(f"Removed existing demo data ({deleted} rows).")

    def _users(self) -> dict[str, User]:
        users: dict[str, User] = {}
        admin = User.objects.create_superuser(
            email=ADMIN_EMAIL, password=DEMO_PASSWORD, first_name="Riley", last_name="Morgan"
        )
        admin.headline = "Platform administrator"
        admin.save(update_fields=["headline"])
        users[admin.email] = admin
        for email, first, last, headline in INSTRUCTORS:
            users[email] = User.objects.create_user(
                email=email,
                password=DEMO_PASSWORD,
                first_name=first,
                last_name=last,
                headline=headline,
                role=User.Role.INSTRUCTOR,
            )
        for email, first, last in STUDENTS:
            users[email] = User.objects.create_user(
                email=email, password=DEMO_PASSWORD, first_name=first, last_name=last
            )
        return users

    def _categories(self) -> dict[str, Category]:
        result = {}
        for name, description in CATEGORIES:
            result[name], _ = Category.objects.get_or_create(
                name=name,
                defaults={"slug": unique_slug(Category, name), "description": description},
            )
        return result

    def _course(self, spec: dict, users: dict, categories: dict) -> Course:
        course = Course.objects.create(
            title=spec["title"],
            slug=unique_slug(Course, spec["title"]),
            summary=spec["summary"],
            description=spec["description"],
            category=categories[spec["category"]],
            level=spec["level"],
            status=spec["status"],
            owner=users[spec["owner"]],
            cover_color=spec["cover_color"],
            tags=spec["tags"],
            start_date=(self.now - timedelta(days=21)).date(),
            end_date=(self.now + timedelta(days=60)).date(),
            published_at=self.now - timedelta(days=30) if spec["status"] == "published" else None,
        )
        for m_idx, (m_title, m_summary, lessons) in enumerate(spec["modules"], start=1):
            module = Module.objects.create(
                course=course, title=m_title, summary=m_summary, order=m_idx
            )
            for l_idx, (l_title, content) in enumerate(lessons, start=1):
                Lesson.objects.create(
                    module=module,
                    title=l_title,
                    content=content,
                    order=l_idx,
                    duration_minutes=10 + 5 * ((m_idx + l_idx) % 4),
                    is_preview=m_idx == 1 and l_idx == 1,
                    kind=Lesson.Kind.VIDEO if (m_idx + l_idx) % 5 == 0 else Lesson.Kind.ARTICLE,
                )

        for title, description, rubric, due_days in spec["assignments"]:
            Assignment.objects.create(
                course=course,
                title=title,
                description=description,
                rubric=rubric,
                due_at=(self.now + timedelta(days=due_days)).replace(hour=17, minute=0, second=0),
                max_points=100,
                status=PublishStatus.PUBLISHED,
                created_by=course.owner,
            )

        if spec["quiz"]:
            quiz_title, questions = spec["quiz"]
            quiz = Quiz.objects.create(
                course=course,
                title=quiz_title,
                description="Check your understanding of the key ideas.",
                status=PublishStatus.PUBLISHED,
                created_by=course.owner,
            )
            Question.objects.bulk_create(
                [
                    Question(
                        quiz=quiz,
                        prompt=prompt,
                        choices=choices,
                        correct_index=correct,
                        explanation=explanation,
                        order=i,
                    )
                    for i, (prompt, choices, correct, explanation) in enumerate(questions, start=1)
                ]
            )
        return course

    def _activity(self, course: Course, spec: dict, users: dict):
        lessons = list(
            Lesson.objects.filter(module__course=course).order_by("module__order", "order")
        )
        students = [users[s[0]] for s in STUDENTS]
        sam = users[STUDENTS[0][0]]
        plan = {
            "Python for Data Analysis": 0.62,
            "Modern React Development": 0.3,
            "Docker & Kubernetes Fundamentals": 0.12,
        }

        enrolled: list[Enrollment] = []
        for student in students:
            if student == sam:
                if course.title not in plan:
                    continue
                fraction = plan[course.title]
            else:
                if self.rng.random() < 0.35:
                    continue
                fraction = self.rng.choice([0, 0.15, 0.35, 0.5, 0.7, 0.85, 1.0])
            enrollment = Enrollment.objects.create(user=student, course=course)
            done = round(len(lessons) * fraction)
            for i, lesson in enumerate(lessons[:done]):
                LessonProgress.objects.create(
                    enrollment=enrollment,
                    lesson=lesson,
                    completed_at=self.now - timedelta(days=self.rng.randint(0, 13), hours=i),
                )
            recompute_progress(enrollment)
            Enrollment.objects.filter(pk=enrollment.pk).update(
                created_at=self.now - timedelta(days=self.rng.randint(1, 29)),
                last_accessed_at=self.now - timedelta(hours=self.rng.randint(1, 96)),
            )
            enrolled.append(enrollment)

        owner = course.owner
        for assignment in course.assignments.all():
            for enrollment in enrolled:
                student = enrollment.user
                if student == sam:
                    # Leave one ungraded submission for instructors to try the AI grader on.
                    if course.title == "Python for Data Analysis" and assignment.title.startswith(
                        "Clean"
                    ):
                        Submission.objects.create(
                            assignment=assignment, student=sam, content=SAMPLE_SUBMISSION
                        )
                    continue
                if self.rng.random() < 0.45 or enrollment.progress < 30:
                    continue
                submission = Submission.objects.create(
                    assignment=assignment,
                    student=student,
                    content=SAMPLE_SUBMISSION
                    if self.rng.random() < 0.5
                    else (
                        f"My approach to “{assignment.title}”: I followed the brief step by step, "
                        f"documented each decision and tested my results against the rubric."
                    ),
                    submitted_at=self.now - timedelta(days=self.rng.randint(0, 6)),
                )
                if self.rng.random() < 0.6:
                    submission.score = self.rng.choice([62, 71, 78, 84, 88, 93, 97])
                    submission.feedback = "Good work — see inline comments for next steps."
                    submission.status = Submission.Status.GRADED
                    submission.graded_by = owner
                    submission.graded_at = self.now - timedelta(days=self.rng.randint(0, 3))
                    submission.save()

        for quiz in course.quizzes.prefetch_related("questions"):
            questions = list(quiz.questions.all())
            for enrollment in enrolled:
                if enrollment.progress < 40 or self.rng.random() < 0.4:
                    continue
                answers = [
                    q.correct_index
                    if self.rng.random() < 0.75
                    else (q.correct_index + 1) % len(q.choices)
                    for q in questions
                ]
                correct = sum(a == q.correct_index for a, q in zip(answers, questions, strict=True))
                score = round(correct * 100 / len(questions), 1)
                QuizAttempt.objects.create(
                    quiz=quiz,
                    student=enrollment.user,
                    answers=answers,
                    correct_count=correct,
                    total=len(questions),
                    score=score,
                    passed=score >= quiz.pass_score,
                )

        for i, (title, body) in enumerate(ANNOUNCEMENTS):
            announcement = Announcement.objects.create(
                course=course, author=owner, title=title, body=body, pinned=i == 0
            )
            Announcement.objects.filter(pk=announcement.pk).update(
                created_at=self.now - timedelta(days=20 - i * 12)
            )
            fan_out_announcement(announcement.pk)

    def _summary(self):
        self.stdout.write(self.style.SUCCESS("\nDemo data loaded."))
        self.stdout.write(f"\n  Password for every demo account: {DEMO_PASSWORD}\n")
        rows = [
            ("Administrator", ADMIN_EMAIL),
            ("Instructor", INSTRUCTORS[0][0]),
            ("Instructor", INSTRUCTORS[1][0]),
            ("Student", STUDENTS[0][0]),
        ]
        for role, email in rows:
            self.stdout.write(f"  {role:<14} {email}")
        self.stdout.write(
            f"\n  {Course.objects.count()} courses · {Lesson.objects.count()} lessons · "
            f"{Enrollment.objects.count()} enrollments · {Submission.objects.count()} submissions\n"
        )
