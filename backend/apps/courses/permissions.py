from rest_framework.permissions import SAFE_METHODS, IsAuthenticated


def _course_of(obj):
    for attr in ("course", "module"):
        if hasattr(obj, attr):
            target = getattr(obj, attr)
            return target if attr == "course" else target.course
    return obj


class IsCourseStaffOrReadOnly(IsAuthenticated):
    """Writes on a course (or a module/lesson/announcement of it) require course staff."""

    message = "Only the course's instructors can modify it."

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        # Learner actions (enroll, complete lesson, …) are authorised by the service layer.
        if getattr(view, "action", None) in getattr(view, "learner_actions", ()):
            return True
        return _course_of(obj).is_managed_by(request.user)
