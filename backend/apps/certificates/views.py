from django.db.models import Q
from django.shortcuts import get_object_or_404
from django_filters import rest_framework as filters
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.courses.models import Course

from .models import Certificate
from .serializers import CertificateSerializer, PublicCertificateSerializer, RevokeSerializer
from .services import revoke_certificate


class CertificateFilter(filters.FilterSet):
    course = filters.CharFilter(field_name="course__slug")
    mine = filters.BooleanFilter(method="filter_mine")

    class Meta:
        model = Certificate
        fields = ["course", "mine"]

    def filter_mine(self, qs, name, value):
        return qs.filter(user=self.request.user) if value else qs


class CertificateViewSet(viewsets.ReadOnlyModelViewSet):
    """Learners see their own certificates; staff also see those of their courses."""

    serializer_class = CertificateSerializer
    filterset_class = CertificateFilter
    lookup_field = "code"
    ordering_fields = ["issued_at"]
    ordering = ["-issued_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # OpenAPI schema generation
            return Certificate.objects.none()
        user = self.request.user
        qs = Certificate.objects.select_related("course")
        if user.is_admin:
            return qs
        managed = Course.objects.managed_by(user).values("pk")
        return qs.filter(Q(user=user) | Q(course__in=managed))

    @extend_schema(request=RevokeSerializer, responses=CertificateSerializer)
    @action(detail=True, methods=["post"])
    def revoke(self, request, code=None):
        certificate = self.get_object()
        course = certificate.course
        if not (request.user.is_admin or (course and course.is_managed_by(request.user))):
            raise PermissionDenied("Only the course's instructors can revoke a certificate.")
        serializer = RevokeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        revoke_certificate(certificate, reason=serializer.validated_data["reason"])
        return Response(CertificateSerializer(certificate).data)


class VerifyCertificateView(APIView):
    """Public check that a certificate code is genuine."""

    authentication_classes = []  # an expired session must not block a public page
    permission_classes = [AllowAny]

    @extend_schema(responses=PublicCertificateSerializer, auth=[])
    def get(self, request, code):
        certificate = get_object_or_404(Certificate, code=code.strip().upper())
        return Response(PublicCertificateSerializer(certificate).data)
