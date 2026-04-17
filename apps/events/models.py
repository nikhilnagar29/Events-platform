from django.conf import settings
from django.db import models


class Event(models.Model):
    """
    Event model created by Facilitators.
    Stores event details with optional capacity limit.
    """

    title = models.CharField(max_length=255)
    description = models.TextField()
    language = models.CharField(max_length=50, db_index=True)
    location = models.CharField(max_length=255, db_index=True)
    starts_at = models.DateTimeField(db_index=True)
    ends_at = models.DateTimeField()
    capacity = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Maximum number of enrollments. Leave empty for unlimited.",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_events",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "events"
        ordering = ["starts_at"]
        indexes = [
            models.Index(fields=["starts_at", "language"], name="idx_event_starts_lang"),
            models.Index(fields=["location", "starts_at"], name="idx_event_loc_starts"),
        ]

    def __str__(self):
        return f"{self.title} ({self.starts_at})"

    def get_total_enrollments(self):
        """Count of active (non-canceled) enrollments."""
        # Use annotation if available, otherwise query
        if hasattr(self, "_total_enrollments_cache"):
            return self._total_enrollments_cache
        return self.enrollments.filter(status="enrolled").count()

    @property
    def is_full(self):
        """Check if event is at capacity."""
        if self.capacity is None:
            return False
        return self.get_total_enrollments() >= self.capacity
