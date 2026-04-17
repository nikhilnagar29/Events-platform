import random
import string

from django.conf import settings
from django.db import models


class Profile(models.Model):
    """
    Extends the default Django User with role and OTP verification fields.
    Uses OneToOne to User — keeps the default User model unchanged.
    """

    ROLE_CHOICES = [
        ("seeker", "Seeker"),
        ("facilitator", "Facilitator"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    is_email_verified = models.BooleanField(default=False)
    otp_code = models.CharField(max_length=6, blank=True, null=True)
    otp_created_at = models.DateTimeField(blank=True, null=True)
    otp_attempts = models.IntegerField(default=0)

    class Meta:
        db_table = "user_profiles"

    def __str__(self):
        return f"{self.user.email} ({self.role})"

    def generate_otp(self):
        """Generate a random 6-digit OTP and save it."""
        from django.utils import timezone

        self.otp_code = "".join(random.choices(string.digits, k=6))
        self.otp_created_at = timezone.now()
        self.otp_attempts = 0
        self.save(update_fields=["otp_code", "otp_created_at", "otp_attempts"])
        return self.otp_code

    def is_otp_valid(self, otp):
        """Check if OTP matches, hasn't expired (5 min), and attempts not exceeded."""
        from django.utils import timezone

        if not self.otp_code or not self.otp_created_at:
            return False

        # Check max attempts
        if self.otp_attempts >= settings.OTP_MAX_ATTEMPTS:
            return False

        # Check expiry
        elapsed = (timezone.now() - self.otp_created_at).total_seconds()
        if elapsed > settings.OTP_EXPIRY_MINUTES * 60:
            return False

        # Increment attempts
        self.otp_attempts += 1
        self.save(update_fields=["otp_attempts"])

        return self.otp_code == otp
