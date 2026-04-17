from django.contrib import admin
from django.contrib.auth import get_user_model

from apps.users.models import Profile

User = get_user_model()


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "is_email_verified", "otp_attempts")
    list_filter = ("role", "is_email_verified")
    search_fields = ("user__email",)
    readonly_fields = ("otp_code", "otp_created_at", "otp_attempts")
