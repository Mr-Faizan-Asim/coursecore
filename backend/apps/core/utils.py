from django.utils.text import slugify


def unique_slug(
    model, value: str, *, field: str = "slug", max_length: int = 80, instance=None
) -> str:
    """Return a slug for ``value`` that is unique for ``model.field``."""

    base = slugify(value)[: max_length - 6] or "item"
    candidate = base
    qs = model._default_manager.all()
    if instance is not None and instance.pk:
        qs = qs.exclude(pk=instance.pk)
    counter = 2
    while qs.filter(**{field: candidate}).exists():
        candidate = f"{base}-{counter}"
        counter += 1
    return candidate
