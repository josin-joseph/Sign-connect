from django.urls import path

from .views import (
    CreateMeetingView,
    MeetingDetailView,
    MeetingEndView,
    MeetingHistoryView,
    MeetingJoinView,
    MeetingLeaveView,
    MeetingTokenView,
)

urlpatterns = [
    path("", CreateMeetingView.as_view(), name="meeting-create"),
    path("history/", MeetingHistoryView.as_view(), name="meeting-history"),
    path("<str:code>/", MeetingDetailView.as_view(), name="meeting-detail"),
    path("<str:code>/join/", MeetingJoinView.as_view(), name="meeting-join"),
    path("<str:code>/token/", MeetingTokenView.as_view(), name="meeting-token"),
    path("<str:code>/leave/", MeetingLeaveView.as_view(), name="meeting-leave"),
    path("<str:code>/end/", MeetingEndView.as_view(), name="meeting-end"),
]
