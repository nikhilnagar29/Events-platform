from rest_framework import serializers

from apps.events.models import Event


class EventSerializer(serializers.ModelSerializer):
    """
    Full event serializer for CRUD operations.
    Includes computed fields: total_enrollments, available_seats.
    """

    total_enrollments = serializers.IntegerField(read_only=True)
    available_seats = serializers.SerializerMethodField()
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)

    class Meta:
        model = Event
        fields = [
            "id",
            "title",
            "description",
            "language",
            "location",
            "starts_at",
            "ends_at",
            "capacity",
            "created_by",
            "created_by_email",
            "total_enrollments",
            "available_seats",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_by", "created_at", "updated_at"]

    def get_available_seats(self, obj):
        if obj.capacity is None:
            return None
        total = getattr(obj, "total_enrollments", None)
        if total is None:
            total = obj.get_total_enrollments()
        return max(0, obj.capacity - total)

    def validate(self, attrs):
        starts_at = attrs.get("starts_at")
        ends_at = attrs.get("ends_at")

        if starts_at and ends_at and ends_at <= starts_at:
            raise serializers.ValidationError(
                {"ends_at": "End time must be after start time."}
            )

        return attrs


class EventListSerializer(serializers.ModelSerializer):
    """Lighter serializer for list views (no description body)."""

    total_enrollments = serializers.IntegerField(read_only=True)
    available_seats = serializers.SerializerMethodField()
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)

    class Meta:
        model = Event
        fields = [
            "id",
            "title",
            "language",
            "location",
            "starts_at",
            "ends_at",
            "capacity",
            "created_by_email",
            "total_enrollments",
            "available_seats",
        ]

    def get_available_seats(self, obj):
        if obj.capacity is None:
            return None
        total = getattr(obj, "total_enrollments", None)
        if total is None:
            total = obj.get_total_enrollments()
        return max(0, obj.capacity - total)
