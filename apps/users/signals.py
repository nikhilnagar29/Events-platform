from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.users.models import Profile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_user_profile(sender, instance, created, **kwargs):
    """
    Auto-create a Profile when a User is created (if not already exists).
    The role will be set later during signup serializer save.
    """
    if created and not hasattr(instance, "_skip_profile_creation"):
        Profile.objects.get_or_create(user=instance, defaults={"role": "seeker"})
