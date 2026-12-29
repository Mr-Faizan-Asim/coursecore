from django.urls import path

from .views import CourseAnalyticsView, OverviewView

urlpatterns = [
    path("overview/", OverviewView.as_view(), name="analytics-overview"),
    path("courses/<slug:slug>/", CourseAnalyticsView.as_view(), name="analytics-course"),
]
