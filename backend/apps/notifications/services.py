from collections.abc import Iterable

from .models import Notification


def notify(
    users: Iterable,
    *,
    kind: str,
    title: str,
    body: str = "",
    url: str = "",
    dedupe_key: str = "",
) -> int:
    """Create one notification per user. Returns the number created.

    When ``dedupe_key`` is given, users who already have a notification with the
    same key are skipped — this keeps periodic jobs (reminders) idempotent.
    """

    users = list(users)
    if dedupe_key:
        already = set(
            Notification.objects.filter(dedupe_key=dedupe_key, user__in=users).values_list(
                "user_id", flat=True
            )
        )
        users = [u for u in users if u.pk not in already]
    Notification.objects.bulk_create(
        [
            Notification(
                user=u, kind=kind, title=title[:200], body=body, url=url, dedupe_key=dedupe_key
            )
            for u in users
        ]
    )
    return len(users)
