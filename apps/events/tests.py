from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.events.models import Event

User = get_user_model()


class EventTestCase(TestCase):
    """Tests for CRUD events, filtering, search, and RBAC."""

    def setUp(self):
        self.client = APIClient()

        # Create facilitator
        self.facilitator = User.objects.create_user(
            username="fac@test.com", email="fac@test.com", password="FacPass123!"
        )
        self.facilitator.profile.role = "facilitator"
        self.facilitator.profile.is_email_verified = True
        self.facilitator.profile.save()

        # Create seeker
        self.seeker = User.objects.create_user(
            username="seek@test.com", email="seek@test.com", password="SeekPass123!"
        )
        self.seeker.profile.role = "seeker"
        self.seeker.profile.is_email_verified = True
        self.seeker.profile.save()

        # Get JWT tokens
        self.fac_token = self._get_token("fac@test.com", "FacPass123!")
        self.seek_token = self._get_token("seek@test.com", "SeekPass123!")

        # Create sample event
        self.event = Event.objects.create(
            title="Python Workshop",
            description="Learn Python basics",
            language="English",
            location="New York",
            starts_at=timezone.now() + timedelta(days=7),
            ends_at=timezone.now() + timedelta(days=7, hours=2),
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

    def test_list_events(self):
        """Any authenticated user can list events."""
        response = self.client.get("/events/", **self._auth(self.seek_token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_create_event_facilitator(self):
        """Facilitator can create events."""
        response = self.client.post(
            "/events/",
            {
                "title": "New Event",
                "description": "A new event",
                "language": "Spanish",
                "location": "Madrid",
                "starts_at": (timezone.now() + timedelta(days=10)).isoformat(),
                "ends_at": (timezone.now() + timedelta(days=10, hours=2)).isoformat(),
                "capacity": 30,
            },
            format="json",
            **self._auth(self.fac_token),
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["title"], "New Event")
        self.assertEqual(response.data["created_by"], self.facilitator.id)

    def test_create_event_seeker_forbidden(self):
        """Seeker cannot create events."""
        response = self.client.post(
            "/events/",
            {
                "title": "Forbidden Event",
                "description": "Should fail",
                "language": "English",
                "location": "NYC",
                "starts_at": (timezone.now() + timedelta(days=10)).isoformat(),
                "ends_at": (timezone.now() + timedelta(days=10, hours=2)).isoformat(),
            },
            format="json",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_update_event_owner(self):
        """Event creator can update their event."""
        response = self.client.patch(
            f"/events/{self.event.id}/",
            {"title": "Updated Title"},
            format="json",
            **self._auth(self.fac_token),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Updated Title")

    def test_update_event_other_facilitator_forbidden(self):
        """Another facilitator cannot update someone else's event."""
        other_fac = User.objects.create_user(
            username="other@test.com", email="other@test.com", password="OtherPass123!"
        )
        other_fac.profile.role = "facilitator"
        other_fac.profile.is_email_verified = True
        other_fac.profile.save()
        other_token = self._get_token("other@test.com", "OtherPass123!")

        response = self.client.patch(
            f"/events/{self.event.id}/",
            {"title": "Hacked Title"},
            format="json",
            **self._auth(other_token),
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_delete_event_owner(self):
        """Event creator can delete their event."""
        response = self.client.delete(
            f"/events/{self.event.id}/",
            **self._auth(self.fac_token),
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Event.objects.count(), 0)

    def test_filter_by_location(self):
        """Filter events by location."""
        response = self.client.get(
            "/events/?location=New York",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_filter_by_language(self):
        """Filter events by language."""
        response = self.client.get(
            "/events/?language=English",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.data["count"], 1)

        response = self.client.get(
            "/events/?language=French",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.data["count"], 0)

    def test_search_by_q(self):
        """Search events by title/description."""
        response = self.client.get(
            "/events/?q=Python",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.data["count"], 1)

        response = self.client.get(
            "/events/?q=Java",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.data["count"], 0)

    def test_my_events_facilitator(self):
        """Facilitator can list their own events."""
        response = self.client.get(
            "/events/my/",
            **self._auth(self.fac_token),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_my_events_seeker_forbidden(self):
        """Seeker cannot access /events/my/."""
        response = self.client.get(
            "/events/my/",
            **self._auth(self.seek_token),
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
