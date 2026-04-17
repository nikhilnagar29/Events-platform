from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task(bind=True, max_retries=3)
def send_otp_email(self, email, otp_code):
    """Send OTP verification email to the user."""
    try:
        send_mail(
            subject="Ahoum - Verify Your Email",
            message=(
                f"Your verification code is: {otp_code}\n\n"
                f"This code expires in {settings.OTP_EXPIRY_MINUTES} minutes.\n"
                f"Do not share this code with anyone."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
    except Exception as exc:
        raise self.retry(exc=exc, countdown=30)
