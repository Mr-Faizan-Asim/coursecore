from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CertificateViewSet, VerifyCertificateView

router = DefaultRouter()
router.register("certificates", CertificateViewSet, basename="certificate")

urlpatterns = [
    path(
        "certificates/verify/<str:code>/",
        VerifyCertificateView.as_view(),
        name="certificate-verify",
    ),
    path("", include(router.urls)),
]
