from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

User = get_user_model()


class SignupSerializer(serializers.Serializer):
    """
    Signup with email, password, and role. No username field.
    Creates a User (username=email) and assigns the role to the Profile.
    """

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    role = serializers.ChoiceField(choices=["seeker", "facilitator"])

    def validate_email(self, value):
        value = value.lower().strip()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        email = validated_data["email"]
        password = validated_data["password"]
        role = validated_data["role"]

        user = User.objects.create_user(
            username=email,  # Use email as username
            email=email,
            password=password,
        )

        # Update the profile role (created via signal)
        user.profile.role = role
        user.profile.save(update_fields=["role"])

        return user


class VerifyEmailSerializer(serializers.Serializer):
    """Verify email using 6-digit OTP."""

    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6, min_length=6)

    def validate_email(self, value):
        return value.lower().strip()


class LoginSerializer(serializers.Serializer):
    """Login with email and password. Returns JWT tokens."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate_email(self, value):
        return value.lower().strip()


class UserProfileSerializer(serializers.Serializer):
    """Read-only user profile serializer."""

    id = serializers.IntegerField(source="user.id")
    email = serializers.EmailField(source="user.email")
    role = serializers.CharField()
    is_email_verified = serializers.BooleanField()
    date_joined = serializers.DateTimeField(source="user.date_joined")
