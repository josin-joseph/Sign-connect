import uuid
import secrets

from django.conf import settings
from django.db import models


class MeetingRoom(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        LIVE = "live", "Live"
        ENDED = "ended", "Ended"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    host = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="hosted_rooms")
    code = models.CharField(max_length=12, unique=True, db_index=True, blank=True)
    room_name = models.CharField(max_length=80, unique=True, blank=True)
    title = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SCHEDULED)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.code:
            alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
            self.code = "".join(secrets.choice(alphabet) for _ in range(8))
        if not self.room_name:
            self.room_name = f"meeting_{self.id.hex}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title or f"Meeting {self.code or self.id}"


class MeetingParticipant(models.Model):
    class Role(models.TextChoices):
        HOST = "host", "Host"
        PARTICIPANT = "participant", "Participant"

    room = models.ForeignKey(MeetingRoom, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="meeting_participations", null=True, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PARTICIPANT)
    is_allowed = models.BooleanField(default=True)
    display_name = models.CharField(max_length=120)
    joined_at = models.DateTimeField(null=True, blank=True)
    left_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["room", "user"], condition=models.Q(user__isnull=False), name="unique_user_per_meeting"),
        ]
