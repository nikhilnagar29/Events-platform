from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from apps.users.views import (
    LoginView,
    ProfileView,
    ResendOTPView,
    SignupView,
    VerifyEmailView,
)

urlpatterns = [
    path("signup", SignupView.as_view(), name="auth-signup"),
    path("verify-email", VerifyEmailView.as_view(), name="auth-verify-email"),
    path("resend-otp", ResendOTPView.as_view(), name="auth-resend-otp"),
    path("login", LoginView.as_view(), name="auth-login"),
    path("refresh", TokenRefreshView.as_view(), name="auth-refresh"),
    path("profile", ProfileView.as_view(), name="auth-profile"),
]
