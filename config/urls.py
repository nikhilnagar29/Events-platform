"""
URL configuration for Ahoum Events Platform.
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("auth/", include("apps.users.urls")),
    path("events/", include("apps.events.urls")),
    path("enrollments/", include("apps.enrollments.urls")),
]
