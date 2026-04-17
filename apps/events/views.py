from django.db.models import Count, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.events.filters import EventFilter
from apps.events.models import Event
from apps.events.permissions import IsFacilitatorOwner
from apps.events.serializers import EventListSerializer, EventSerializer
from apps.users.permissions import IsFacilitator


class EventViewSet(viewsets.ModelViewSet):
    """
    Events API:
    - LIST: any authenticated user, with filtering/search/ordering
    - CREATE: facilitators only
    - UPDATE/DELETE: facilitator who created the event only
    - MY EVENTS: facilitator's own events with enrollment counts
    """

    filterset_class = EventFilter
    ordering_fields = ["starts_at", "created_at", "title"]
    ordering = ["starts_at"]

    def get_queryset(self):
        """Annotate with enrollment count for efficient queries."""
        return Event.objects.select_related("created_by").annotate(
            total_enrollments=Count(
                "enrollments",
                filter=Q(enrollments__status="enrolled"),
            )
        )

    def get_serializer_class(self):
        if self.action == "list":
            return EventListSerializer
        return EventSerializer

    def get_permissions(self):
        if self.action in ("create",):
            return [IsAuthenticated(), IsFacilitator()]
        elif self.action in ("update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsFacilitator(), IsFacilitatorOwner()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        """Auto-set created_by to the authenticated facilitator."""
        serializer.save(created_by=self.request.user)

    @action(detail=False, methods=["get"], url_path="my")
    def my_events(self, request):
        """
        GET /events/my/
        List events created by the authenticated facilitator,
        including total_enrollments and available_seats.
        """
        if not hasattr(request.user, "profile") or request.user.profile.role != "facilitator":
            return Response(
                {"detail": "Only facilitators can access this endpoint.", "code": "forbidden"},
                status=status.HTTP_403_FORBIDDEN,
            )

        queryset = self.get_queryset().filter(created_by=request.user)
        queryset = self.filter_queryset(queryset)

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = EventSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = EventSerializer(queryset, many=True)
        return Response(serializer.data)
