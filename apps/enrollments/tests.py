from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.enrollments.models import Enrollment
from apps.events.models import Event

User = get_user_model()


class EnrollmentTestCase(TestCase):
    """Tests for enrollment, cancellation, capacity, past/upcoming."""

    def setUp(self):
        self.client = APIClient()

        # Facilitator
        self.facilitator = User.objects.create_user(
            username="fac@test.com", email="fac@test.com", password="FacPass123!"
        )
        self.facilitator.profile.role = "facilitator"
        self.facilitator.profile.is_email_verified = True
        self.facilitator.profile.save()

        # Seeker
        self.seeker = User.objects.create_user(
            username="seek@test.com", email="seek@test.com", password="SeekPass123!"
        )
        self.seeker.profile.role = "seeker"
        self.seeker.profile.is_email_verified = True
        self.seeker.profile.save()

        self.seek_token = self._get_token("seek@test.com", "SeekPass123!")
        self.fac_token = self._get_token("fac@test.com", "FacPass123!")

        # Upcoming event
        self.event = Event.objects.create(
            title="Future Event",
            description="An upcoming event",
            language="English",
            location="London",
            starts_at=timezone.now() + timedelta(days=5),
            ends_at=timezone.now() + timedelta(days=5, hours=2),
            capacity=2,
            created_by=self.facilitator,
        )

        # Past event
        self.past_event = Event.objects.create(
            title="Past Event",
            description="A past event",
            language="English",
            location="London",
            starts_at=timezone.now() - timedelta(days=5),
            ends_at=timezone.now() - timedelta(days=5, hours=-2),
            capacity=50,
            created_by=self.facilitator,
        )

    def _get_token(self, email, password):
        response = self.client.post(
            "/auth/login",
            {"email": email, "password": password},
            format="json",
        )
        return response.data["access"]

    def _auth(self, token):
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_enroll_success(self):
        """Seeker can enroll in an event."""
        response = self.client.post(
            "/enrollments/",
            {"event_id": self.event.id},
            format="json",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], "enrolled")

    def test_enroll_facilitator_forbidden(self):
        """Facilitator cannot enroll in events."""
        response = self.client.post(
            "/enrollments/",
            {"event_id": self.event.id},
            format="json",
            **self._auth(self.fac_token),
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_double_enroll_prevented(self):
        """Same seeker cannot enroll in same event twice."""
        self.client.post(
            "/enrollments/",
            {"event_id": self.event.id},
            format="json",
            **self._auth(self.seek_token),
        )
        response = self.client.post(
            "/enrollments/",
            {"event_id": self.event.id},
            format="json",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_capacity_enforcement(self):
        """Cannot enroll when event is at full capacity."""
        # Fill up the event (capacity=2)
        for i in range(2):
            user = User.objects.create_user(
                username=f"fill{i}@test.com", email=f"fill{i}@test.com", password="Pass123!"
            )
            user.profile.role = "seeker"
            user.profile.is_email_verified = True
            user.profile.save()
            Enrollment.objects.create(event=self.event, seeker=user, status="enrolled")

        # Now try to enroll
        response = self.client.post(
            "/enrollments/",
            {"event_id": self.event.id},
            format="json",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cancel_enrollment(self):
        """Seeker can cancel their enrollment."""
        enroll_resp = self.client.post(
            "/enrollments/",
            {"event_id": self.event.id},
            format="json",
            **self._auth(self.seek_token),
        )
        enrollment_id = enroll_resp.data["id"]

        response = self.client.delete(
            f"/enrollments/{enrollment_id}/",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        enrollment = Enrollment.objects.get(id=enrollment_id)
        self.assertEqual(enrollment.status, "canceled")

    def test_re_enroll_after_cancel(self):
        """Seeker can re-enroll after canceling."""
        enroll_resp = self.client.post(
            "/enrollments/",
            {"event_id": self.event.id},
            format="json",
            **self._auth(self.seek_token),
        )
        enrollment_id = enroll_resp.data["id"]

        # Cancel
        self.client.delete(
            f"/enrollments/{enrollment_id}/",
            **self._auth(self.seek_token),
        )

        # Re-enroll
        response = self.client.post(
            "/enrollments/",
            {"event_id": self.event.id},
            format="json",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], "enrolled")

    def test_upcoming_enrollments(self):
        """List only upcoming enrollments."""
        Enrollment.objects.create(event=self.event, seeker=self.seeker, status="enrolled")
        Enrollment.objects.create(event=self.past_event, seeker=self.seeker, status="enrolled")

        response = self.client.get(
            "/enrollments/upcoming/",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["event_title"], "Future Event")

    def test_past_enrollments(self):
        """List only past enrollments."""
        Enrollment.objects.create(event=self.event, seeker=self.seeker, status="enrolled")
        Enrollment.objects.create(event=self.past_event, seeker=self.seeker, status="enrolled")

        response = self.client.get(
            "/enrollments/past/",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["event_title"], "Past Event")
