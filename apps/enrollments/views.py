from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.enrollments.models import Enrollment
from apps.enrollments.permissions import IsEnrollmentOwner
from apps.enrollments.serializers import EnrollmentDetailSerializer, EnrollSerializer
from apps.users.permissions import IsSeeker


class EnrollView(APIView):
    """
    POST /enrollments/
    Enroll the authenticated seeker in an event.
    """

    permission_classes = [IsAuthenticated, IsSeeker]

    def post(self, request):
        serializer = EnrollSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        enrollment = serializer.save()

        return Response(
            EnrollmentDetailSerializer(enrollment).data,
            status=status.HTTP_201_CREATED,
        )


class CancelEnrollmentView(APIView):
    """
    DELETE /enrollments/<id>/
    Cancel an enrollment (set status=canceled). Only the enrollment owner can cancel.
    """

    permission_classes = [IsAuthenticated, IsSeeker]

    def delete(self, request, pk):
        try:
            enrollment = Enrollment.objects.select_related("event").get(pk=pk)
        except Enrollment.DoesNotExist:
            return Response(
                {"detail": "Enrollment not found.", "code": "not_found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Check ownership
        permission = IsEnrollmentOwner()
        if not permission.has_object_permission(request, self, enrollment):
            return Response(
                {"detail": "You can only cancel your own enrollments.", "code": "forbidden"},
                status=status.HTTP_403_FORBIDDEN,
            )

        if enrollment.status == "canceled":
            return Response(
                {"detail": "Enrollment is already canceled.", "code": "already_canceled"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        enrollment.status = "canceled"
        enrollment.save(update_fields=["status", "updated_at"])

        return Response(
            {"detail": "Enrollment canceled successfully.", "code": "enrollment_canceled"},
            status=status.HTTP_200_OK,
        )


class PastEnrollmentsView(APIView):
    """
    GET /enrollments/past/
    List the seeker's past enrollments (events that have already ended).
    """

    permission_classes = [IsAuthenticated, IsSeeker]

    def get(self, request):
        now = timezone.now()
        enrollments = (
            Enrollment.objects.filter(
                seeker=request.user,
                status="enrolled",
                event__ends_at__lt=now,
            )
            .select_related("event", "seeker")
            .order_by("-event__ends_at")
        )

        # Manual pagination
        from rest_framework.pagination import PageNumberPagination

        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(enrollments, request)
        serializer = EnrollmentDetailSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class UpcomingEnrollmentsView(APIView):
    """
    GET /enrollments/upcoming/
    List the seeker's upcoming enrollments (events that haven't ended yet).
    """

    permission_classes = [IsAuthenticated, IsSeeker]

    def get(self, request):
        now = timezone.now()
        enrollments = (
            Enrollment.objects.filter(
                seeker=request.user,
                status="enrolled",
                event__ends_at__gte=now,
            )
            .select_related("event", "seeker")
            .order_by("event__starts_at")
        )

        from rest_framework.pagination import PageNumberPagination

        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(enrollments, request)
        serializer = EnrollmentDetailSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
