from django.conf import settings
from rest_framework import serializers

from .models import MeetingParticipant, MeetingRoom


class MeetingRoomSerializer(serializers.ModelSerializer):
    room_code = serializers.CharField(source="code", read_only=True)
    host_name = serializers.CharField(source="host.full_name", read_only=True)
    join_url = serializers.SerializerMethodField()

    class Meta:
        model = MeetingRoom
        fields = ["id", "code", "room_code", "room_name", "title", "status", "host_name", "join_url", "created_at", "expires_at", "started_at", "ended_at"]
        read_only_fields = fields

    def get_join_url(self, obj):
        origin = getattr(settings, "WEB_ORIGIN", "http://localhost:5173").rstrip("/")
        return f"{origin}/meet/{obj.code}"


class CreateMeetingSerializer(serializers.ModelSerializer):
    class Meta:
        model = MeetingRoom
        fields = ["title"]
        extra_kwargs = {"title": {"required": False, "allow_blank": True, "max_length": 120}}


class MeetingTokenSerializer(serializers.Serializer):
    server_url = serializers.CharField()
    token = serializers.CharField()
    room_name = serializers.CharField()
    role = serializers.ChoiceField(choices=MeetingParticipant._meta.get_field("role").choices)
