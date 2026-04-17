from rest_framework import permissions


class IsFacilitatorOwner(permissions.BasePermission):
    """
    Object-level permission: only the facilitator who created the event
    can update or delete it.
    """

    message = "Only the event creator can perform this action."

    def has_object_permission(self, request, view, obj):
        return obj.created_by == request.user
