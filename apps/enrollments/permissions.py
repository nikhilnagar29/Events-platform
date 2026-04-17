from rest_framework import permissions


class IsEnrollmentOwner(permissions.BasePermission):
    """Only the seeker who created the enrollment can modify it."""

    message = "You can only manage your own enrollments."

    def has_object_permission(self, request, view, obj):
        return obj.seeker == request.user
