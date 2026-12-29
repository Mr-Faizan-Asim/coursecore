from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AssignmentViewSet, QuizViewSet, SubmissionViewSet

router = DefaultRouter()
router.register("assignments", AssignmentViewSet, basename="assignment")
router.register("submissions", SubmissionViewSet, basename="submission")
router.register("quizzes", QuizViewSet, basename="quiz")

urlpatterns = [path("", include(router.urls))]
