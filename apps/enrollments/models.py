from django.conf import settings
from django.db import models


class Enrollment(models.Model):
    """
    Enrollment model linking a Seeker to an Event.
    Uniqueness constraint prevents double-enrollment (active) per event.
    """

    STATUS_CHOICES = [
        ("enrolled", "Enrolled"),
        ("canceled", "Canceled"),
    ]

    event = models.ForeignKey(
        "events.Event",
        on_delete=models.CASCADE,
        related_name="enrollments",
    )
    seeker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="enrolled")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "enrollments"
        # Prevent same seeker from enrolling in same event more than once
        unique_together = [("event", "seeker")]
        indexes = [
            models.Index(fields=["seeker", "status"], name="idx_enrollment_seeker_status"),
        ]

    def __str__(self):
        return f"{self.seeker.email} → {self.event.title} ({self.status})"
