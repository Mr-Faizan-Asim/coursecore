"""Discussion rules: posting, replying and accepting an answer."""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from .models import Discussion, Reply


@transaction.atomic
def start_discussion(*, author, course, title: str, body: str, lesson=None) -> Discussion:
    from .tasks import notify_new_discussion

    discussion = Discussion.objects.create(
        author=author, course=course, lesson=lesson, title=title, body=body
    )
    transaction.on_commit(lambda: notify_new_discussion.delay(discussion.pk))
    return discussion


@transaction.atomic
def add_reply(*, author, discussion: Discussion, body: str) -> Reply:
    from .tasks import notify_new_reply

    # Lock the row so a reply cannot slip in while staff are locking the discussion.
    discussion = (
        Discussion.objects.select_for_update(of=("self",))
        .select_related("course")
        .get(pk=discussion.pk)
    )
    if discussion.locked and not discussion.course.is_managed_by(author):
        raise PermissionDenied("This discussion is locked.")
    reply = Reply.objects.create(discussion=discussion, author=author, body=body)
    discussion.last_activity_at = timezone.now()
    discussion.save(update_fields=["last_activity_at", "updated_at"])
    transaction.on_commit(lambda: notify_new_reply.delay(reply.pk))
    return reply


@transaction.atomic
def set_answer(*, user, reply: Reply, accepted: bool) -> Reply:
    """Mark or unmark the accepted answer. A discussion has at most one."""

    discussion = (
        Discussion.objects.select_for_update(of=("self",))
        .select_related("course")
        .get(pk=reply.discussion_id)
    )
    if discussion.author_id != user.pk and not discussion.course.is_managed_by(user):
        raise PermissionDenied("Only the person who asked or course staff can choose the answer.")
    if accepted:
        discussion.replies.filter(is_answer=True).exclude(pk=reply.pk).update(is_answer=False)
    reply.is_answer = accepted
    reply.save(update_fields=["is_answer", "updated_at"])
    return reply
