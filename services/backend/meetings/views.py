from datetime import timedelta
import logging
import os

from django.db import transaction
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import MeetingParticipant, MeetingRoom
from .serializers import CreateMeetingSerializer, MeetingRoomSerializer, MeetingTokenSerializer

audit_logger = logging.getLogger("meetings.audit")


def log_meeting_event(event, meeting, user, *, role=None, meeting_status=None):
    audit_logger.info(event, extra={
        "event": event,
        "meeting_id": meeting.id,
        "user_id": user.id,
        "role": role,
        "status": meeting_status or meeting.status,
    })


def meeting_for_code(code, *, lock=False, include_expired=False):
    queryset = MeetingRoom.objects.select_related("host")
    if lock:
        queryset = queryset.select_for_update()
    try:
        meeting = queryset.get(code=code.upper())
    except (MeetingRoom.DoesNotExist, ValueError):
        raise NotFound("Meeting was not found.")
    if not include_expired and meeting.expires_at <= timezone.now():
        raise NotFound("Meeting has expired.")
    return meeting


class CreateMeetingView(generics.CreateAPIView):
    serializer_class = CreateMeetingSerializer
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def perform_create(self, serializer):
        meeting = serializer.save(
            host=self.request.user,
            expires_at=timezone.now() + timedelta(hours=4),
            status=MeetingRoom.Status.SCHEDULED,
        )
        log_meeting_event("meeting.created", meeting, self.request.user, role="host")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(MeetingRoomSerializer(serializer.instance, context={"request": request}).data, status=status.HTTP_201_CREATED)


class MeetingDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, code):
        meeting = meeting_for_code(code)
        return Response(MeetingRoomSerializer(meeting, context={"request": request}).data)


class MeetingJoinView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, code):
        meeting = meeting_for_code(code, lock=True)
        if meeting.status == MeetingRoom.Status.ENDED:
            raise PermissionDenied("This meeting has ended.")
        display_name = request.data.get("display_name", request.user.full_name)
        if not isinstance(display_name, str) or not display_name.strip() or len(display_name.strip()) > 120:
            raise ValidationError({"display_name": "Enter a name up to 120 characters."})
        display_name = display_name.strip()
        participant, _ = MeetingParticipant.objects.get_or_create(
            room=meeting,
            user=request.user,
            defaults={
                "role": "host" if meeting.host_id == request.user.id else "participant",
                "display_name": display_name,
            },
        )
        if not participant.is_allowed:
            raise PermissionDenied("You are not allowed to join this meeting.")
        participant.display_name = display_name
        participant.joined_at = timezone.now()
        participant.left_at = None
        participant.save(update_fields=["display_name", "joined_at", "left_at"])
        if meeting.status == MeetingRoom.Status.SCHEDULED:
            meeting.status = MeetingRoom.Status.LIVE
            meeting.started_at = timezone.now()
            meeting.save(update_fields=["status", "started_at"])
        log_meeting_event("meeting.joined", meeting, request.user, role=participant.role)
        return Response({"accepted": True, "role": participant.role, "meeting": MeetingRoomSerializer(meeting, context={"request": request}).data})


class MeetingTokenView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, code):
        meeting = meeting_for_code(code, lock=True)
        if meeting.status == MeetingRoom.Status.ENDED:
            raise PermissionDenied("This meeting has ended.")
        participant = MeetingParticipant.objects.filter(room=meeting, user=request.user).first()
        if participant is None or not participant.is_allowed:
            raise PermissionDenied("Join this meeting before requesting a room token.")
        server_url = os.getenv("LIVEKIT_URL", "").strip()
        api_key = os.getenv("LIVEKIT_API_KEY", "").strip()
        api_secret = os.getenv("LIVEKIT_API_SECRET", "").strip()
        if not all((server_url, api_key, api_secret)):
            return Response({"detail": "LiveKit is not configured. Add LIVEKIT_URL, LIVEKIT_API_KEY, and LIVEKIT_API_SECRET to the backend environment."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        from livekit import api

        is_host = participant.role == MeetingParticipant.Role.HOST
        token = (
            api.AccessToken(api_key, api_secret)
            .with_identity(f"user_{request.user.id}")
            .with_name(f"{participant.display_name} · {participant.role.title()}")
            .with_ttl(timedelta(minutes=10))
            .with_grants(api.VideoGrants(
                room_join=True,
                room=meeting.room_name,
                can_publish=True,
                can_subscribe=True,
                can_publish_data=True,
                room_admin=is_host,
            ))
            .to_jwt()
        )
        payload = {"server_url": server_url, "token": token, "room_name": meeting.room_name, "role": participant.role}
        log_meeting_event("meeting.token_issued", meeting, request.user, role=participant.role)
        return Response(MeetingTokenSerializer(payload).data)


class MeetingLeaveView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, code):
        meeting = meeting_for_code(code, include_expired=True)
        participant = MeetingParticipant.objects.filter(room=meeting, user=request.user).first()
        if participant and participant.left_at is None:
            participant.left_at = timezone.now()
            participant.save(update_fields=["left_at"])
            log_meeting_event("meeting.left", meeting, request.user, role=participant.role)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeetingEndView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, code):
        meeting = meeting_for_code(code, lock=True)
        if meeting.host_id != request.user.id:
            raise PermissionDenied("Only the meeting host can end this meeting.")
        if meeting.status != MeetingRoom.Status.ENDED:
            now = timezone.now()
            meeting.status = MeetingRoom.Status.ENDED
            meeting.ended_at = now
            meeting.save(update_fields=["status", "ended_at"])
            MeetingParticipant.objects.filter(room=meeting, left_at__isnull=True).update(left_at=now)
            log_meeting_event("meeting.ended", meeting, request.user, role="host")
        return Response({"status": meeting.status})


class MeetingHistoryView(generics.ListAPIView):
    serializer_class = MeetingRoomSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return MeetingRoom.objects.select_related("host").filter(
            participants__user=self.request.user,
        ).order_by("-created_at").distinct()
