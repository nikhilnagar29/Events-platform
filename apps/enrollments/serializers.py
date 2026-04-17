from django.db import IntegrityError
from rest_framework import serializers

from apps.enrollments.models import Enrollment
from apps.events.models import Event


class EnrollSerializer(serializers.Serializer):
    """
    Serializer for enrolling a seeker in an event.
    Validates capacity and uniqueness.
    """

    event_id = serializers.IntegerField()

    def validate_event_id(self, value):
        try:
            event = Event.objects.get(id=value)
        except Event.DoesNotExist:
            raise serializers.ValidationError("Event not found.")
        return value

    def create(self, validated_data):
        event = Event.objects.get(id=validated_data["event_id"])
        seeker = self.context["request"].user

        # Check if already enrolled (active)
        existing = Enrollment.objects.filter(event=event, seeker=seeker).first()

        if existing:
            if existing.status == "enrolled":
                raise serializers.ValidationError(
                    {"detail": "You are already enrolled in this event."}
                )
            # Re-enroll if previously canceled
            if event.is_full:
                raise serializers.ValidationError(
                    {"detail": "This event is at full capacity."}
                )
            existing.status = "enrolled"
            existing.save(update_fields=["status", "updated_at"])
            return existing

        # Check capacity
        if event.is_full:
            raise serializers.ValidationError(
                {"detail": "This event is at full capacity."}
            )

        try:
            enrollment = Enrollment.objects.create(
                event=event,
                seeker=seeker,
                status="enrolled",
            )
        except IntegrityError:
            raise serializers.ValidationError(
                {"detail": "You are already enrolled in this event."}
            )

        return enrollment


class EnrollmentDetailSerializer(serializers.ModelSerializer):
    """Detailed enrollment serializer with event info."""

    event_title = serializers.CharField(source="event.title", read_only=True)
    event_starts_at = serializers.DateTimeField(source="event.starts_at", read_only=True)
    event_ends_at = serializers.DateTimeField(source="event.ends_at", read_only=True)
    event_location = serializers.CharField(source="event.location", read_only=True)
    event_language = serializers.CharField(source="event.language", read_only=True)
    seeker_email = serializers.EmailField(source="seeker.email", read_only=True)

    class Meta:
        model = Enrollment
        fields = [
            "id",
            "event",
            "event_title",
            "event_starts_at",
            "event_ends_at",
            "event_location",
            "event_language",
            "seeker",
            "seeker_email",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
