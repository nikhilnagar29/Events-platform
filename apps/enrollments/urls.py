from django.urls import path

from apps.enrollments.views import (
    CancelEnrollmentView,
    EnrollView,
    PastEnrollmentsView,
    UpcomingEnrollmentsView,
)

urlpatterns = [
    path("", EnrollView.as_view(), name="enrollment-create"),
    path("<int:pk>/", CancelEnrollmentView.as_view(), name="enrollment-cancel"),
    path("past/", PastEnrollmentsView.as_view(), name="enrollment-past"),
    path("upcoming/", UpcomingEnrollmentsView.as_view(), name="enrollment-upcoming"),
]
