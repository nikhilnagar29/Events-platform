from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient

from apps.users.models import Profile

User = get_user_model()


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    CELERY_TASK_ALWAYS_EAGER=True,
    CELERY_TASK_EAGER_PROPAGATES=True,
)
class AuthTestCase(TestCase):
    """Tests for the auth flow: signup, OTP verification, login, refresh."""

    def setUp(self):
        self.client = APIClient()

    @patch("apps.users.views.send_otp_email.delay")
    def test_signup_success(self, mock_send):
        """Test successful signup creates user + profile and sends OTP."""
        response = self.client.post(
            "/auth/signup",
            {"email": "test@example.com", "password": "StrongPass123!", "role": "seeker"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["code"], "signup_success")

        user = User.objects.get(email="test@example.com")
        self.assertEqual(user.profile.role, "seeker")
        self.assertFalse(user.profile.is_email_verified)
        mock_send.assert_called_once()

    @patch("apps.users.views.send_otp_email.delay")
    def test_signup_duplicate_email(self, mock_send):
        """Test signup with existing email fails."""
        User.objects.create_user(username="test@example.com", email="test@example.com", password="pass")
        response = self.client.post(
            "/auth/signup",
            {"email": "test@example.com", "password": "StrongPass123!", "role": "seeker"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("apps.users.views.send_otp_email.delay")
    def test_signup_facilitator(self, mock_send):
        """Test facilitator signup sets correct role."""
        response = self.client.post(
            "/auth/signup",
            {"email": "fac@example.com", "password": "StrongPass123!", "role": "facilitator"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="fac@example.com")
        self.assertEqual(user.profile.role, "facilitator")

    @patch("apps.users.views.send_otp_email.delay")
    def test_verify_email_success(self, mock_send):
        """Test OTP verification marks user as verified."""
        # Signup
        self.client.post(
            "/auth/signup",
            {"email": "test@example.com", "password": "StrongPass123!", "role": "seeker"},
            format="json",
        )
        user = User.objects.get(email="test@example.com")
        otp = user.profile.otp_code

        # Verify
        response = self.client.post(
            "/auth/verify-email",
            {"email": "test@example.com", "otp": otp},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.profile.refresh_from_db()
        self.assertTrue(user.profile.is_email_verified)

    @patch("apps.users.views.send_otp_email.delay")
    def test_verify_email_wrong_otp(self, mock_send):
        """Test wrong OTP fails verification."""
        self.client.post(
            "/auth/signup",
            {"email": "test@example.com", "password": "StrongPass123!", "role": "seeker"},
            format="json",
        )
        response = self.client.post(
            "/auth/verify-email",
            {"email": "test@example.com", "otp": "000000"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("apps.users.views.send_otp_email.delay")
    def test_login_unverified_fails(self, mock_send):
        """Test login with unverified email is rejected."""
        self.client.post(
            "/auth/signup",
            {"email": "test@example.com", "password": "StrongPass123!", "role": "seeker"},
            format="json",
        )
        response = self.client.post(
            "/auth/login",
            {"email": "test@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data["code"], "email_not_verified")

    @patch("apps.users.views.send_otp_email.delay")
    def test_login_verified_success(self, mock_send):
        """Test login after verification returns JWT tokens."""
        self.client.post(
            "/auth/signup",
            {"email": "test@example.com", "password": "StrongPass123!", "role": "seeker"},
            format="json",
        )
        user = User.objects.get(email="test@example.com")
        user.profile.is_email_verified = True
        user.profile.save()

        response = self.client.post(
            "/auth/login",
            {"email": "test@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["role"], "seeker")

    @patch("apps.users.views.send_otp_email.delay")
    def test_login_wrong_password(self, mock_send):
        """Test login with wrong password fails."""
        self.client.post(
            "/auth/signup",
            {"email": "test@example.com", "password": "StrongPass123!", "role": "seeker"},
            format="json",
        )
        user = User.objects.get(email="test@example.com")
        user.profile.is_email_verified = True
        user.profile.save()

        response = self.client.post(
            "/auth/login",
            {"email": "test@example.com", "password": "WrongPass"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    @patch("apps.users.views.send_otp_email.delay")
    def test_profile_authenticated(self, mock_send):
        """Test profile endpoint returns user data when authenticated."""
        self.client.post(
            "/auth/signup",
            {"email": "test@example.com", "password": "StrongPass123!", "role": "seeker"},
            format="json",
        )
        user = User.objects.get(email="test@example.com")
        user.profile.is_email_verified = True
        user.profile.save()

        login_resp = self.client.post(
            "/auth/login",
            {"email": "test@example.com", "password": "StrongPass123!"},
            format="json",
        )
        token = login_resp.data["access"]

        response = self.client.get(
            "/auth/profile",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], "test@example.com")
