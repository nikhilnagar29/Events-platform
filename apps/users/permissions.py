from rest_framework import permissions


class IsFacilitator(permissions.BasePermission):
    """Allow access only to users with the Facilitator role."""

    message = "Only facilitators can perform this action."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and hasattr(request.user, "profile")
            and request.user.profile.role == "facilitator"
        )


class IsSeeker(permissions.BasePermission):
    """Allow access only to users with the Seeker role."""

    message = "Only seekers can perform this action."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and hasattr(request.user, "profile")
            and request.user.profile.role == "seeker"
        )
