from django.contrib.auth import authenticate, get_user_model
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.users.serializers import (
    LoginSerializer,
    SignupSerializer,
    UserProfileSerializer,
    VerifyEmailSerializer,
)
from apps.users.tasks import send_otp_email

User = get_user_model()


class SignupView(APIView):
    """
    POST /auth/signup
    Create an unverified user, generate OTP, send via email.
    """

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        # Generate OTP and send email
        otp = user.profile.generate_otp()
        send_otp_email.delay(user.email, otp)

        return Response(
            {
                "detail": "Account created. Please check your email for the verification code.",
                "code": "signup_success",
            },
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailView(APIView):
    """
    POST /auth/verify-email
    Verify email with OTP { email, otp }.
    """

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        otp = serializer.validated_data["otp"]

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                {"detail": "No account found with this email.", "code": "user_not_found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        if user.profile.is_email_verified:
            return Response(
                {"detail": "Email is already verified.", "code": "already_verified"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if user.profile.otp_attempts >= 5:
            return Response(
                {
                    "detail": "Too many attempts. Please request a new OTP.",
                    "code": "otp_max_attempts",
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        if not user.profile.is_otp_valid(otp):
            return Response(
                {"detail": "Invalid or expired OTP.", "code": "invalid_otp"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Mark as verified and clear OTP
        user.profile.is_email_verified = True
        user.profile.otp_code = None
        user.profile.otp_created_at = None
        user.profile.otp_attempts = 0
        user.profile.save(
            update_fields=["is_email_verified", "otp_code", "otp_created_at", "otp_attempts"]
        )

        return Response(
            {"detail": "Email verified successfully.", "code": "verification_success"},
            status=status.HTTP_200_OK,
        )


class ResendOTPView(APIView):
    """
    POST /auth/resend-otp
    Resend OTP to the user's email. { email }
    """

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        email = request.data.get("email", "").lower().strip()

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                {"detail": "No account found with this email.", "code": "user_not_found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        if user.profile.is_email_verified:
            return Response(
                {"detail": "Email is already verified.", "code": "already_verified"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        otp = user.profile.generate_otp()
        send_otp_email.delay(user.email, otp)

        return Response(
            {"detail": "OTP resent to your email.", "code": "otp_resent"},
            status=status.HTTP_200_OK,
        )


class LoginView(APIView):
    """
    POST /auth/login
    Authenticate with email + password. Returns JWT access & refresh tokens.
    Unverified users cannot log in.
    """

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        # Authenticate using username (which is set to email)
        user = authenticate(request, username=email, password=password)

        if user is None:
            return Response(
                {"detail": "Invalid email or password.", "code": "invalid_credentials"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.profile.is_email_verified:
            return Response(
                {
                    "detail": "Please verify your email before logging in.",
                    "code": "email_not_verified",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # Generate JWT tokens
        refresh = RefreshToken.for_user(user)

        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserProfileSerializer(user.profile).data,
            },
            status=status.HTTP_200_OK,
        )


class ProfileView(APIView):
    """
    GET /auth/profile
    Returns the authenticated user's profile.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            UserProfileSerializer(request.user.profile).data,
            status=status.HTTP_200_OK,
        )
