"""Discussion notifications (run on the Celery worker)."""

from celery import shared_task
from django.contrib.auth import get_user_model
from django.db.models import Q

from apps.courses.models import Enrollment
from apps.notifications.models import Notification
from apps.notifications.services import notify

from .models import Discussion, Reply


def _url(discussion: Discussion) -> str:
    return f"/courses/{discussion.course.slug}/discussions/{discussion.pk}"


def _staff_ids(course) -> set[int]:
    return {course.owner_id, *course.instructors.values_list("pk", flat=True)}


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def notify_new_discussion(discussion_id: int) -> int:
    """Tell the course's instructors that someone started a discussion."""

    discussion = Discussion.objects.select_related("course").filter(pk=discussion_id).first()
    if discussion is None:
        return 0
    recipients = _staff_ids(discussion.course) - {discussion.author_id}
    return notify(
        get_user_model().objects.filter(pk__in=recipients),
        kind=Notification.Kind.DISCUSSION,
        title=f"New discussion: {discussion.title}",
        body=discussion.body[:300],
        url=_url(discussion),
        dedupe_key=f"discussion:{discussion.pk}",
    )


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def notify_new_reply(reply_id: int) -> int:
    """Tell everyone in the discussion about a reply, if they can still open the course."""

    reply = Reply.objects.select_related("discussion__course").filter(pk=reply_id).first()
    if reply is None:
        return 0
    discussion = reply.discussion
    people = {discussion.author_id, *discussion.replies.values_list("author_id", flat=True)}
    people -= {reply.author_id, None}
    enrolled = Enrollment.objects.filter(
        course=discussion.course, status__in=Enrollment.ACTIVE_STATUSES
    ).values("user")
    User = get_user_model()
    recipients = User.objects.filter(pk__in=people).filter(
        Q(pk__in=enrolled) | Q(pk__in=_staff_ids(discussion.course)) | Q(role=User.Role.ADMIN)
    )
    return notify(
        recipients,
        kind=Notification.Kind.DISCUSSION,
        title=f"New reply: {discussion.title}",
        body=reply.body[:300],
        url=_url(discussion),
        dedupe_key=f"reply:{reply.pk}",
    )
