from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AIGraphsView, AIJobViewSet, AIStatusView, TutorThreadViewSet

router = DefaultRouter()
router.register("jobs", AIJobViewSet, basename="ai-job")
router.register("tutor/threads", TutorThreadViewSet, basename="tutor-thread")

urlpatterns = [
    path("status/", AIStatusView.as_view(), name="ai-status"),
    path("graphs/", AIGraphsView.as_view(), name="ai-graphs"),
    path("", include(router.urls)),
]
