from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAdminRole(BasePermission):
    message = "Administrator role required."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_admin)


class IsInstructorOrAdmin(BasePermission):
    message = "Instructor or administrator role required."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.is_instructor or user.is_admin))


class IsInstructorOrAdminForWrites(BasePermission):
    """Anyone authenticated may read; only instructors/admins may write."""

    message = "Only instructors and administrators can modify this resource."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return user.is_instructor or user.is_admin
