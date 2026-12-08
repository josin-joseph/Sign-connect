import secrets
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def populate_meeting_identity(apps, schema_editor):
    MeetingRoom = apps.get_model("meetings", "MeetingRoom")
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    for meeting in MeetingRoom.objects.all().iterator():
        meeting.code = "".join(secrets.choice(alphabet) for _ in range(8))
        meeting.room_name = f"meeting_{meeting.id.hex}"
        meeting.save(update_fields=["code", "room_name"])


class Migration(migrations.Migration):
    dependencies = [
        ("meetings", "0002_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField("meetingroom", "code", models.CharField(blank=True, max_length=12, default="")),
        migrations.AddField("meetingroom", "room_name", models.CharField(blank=True, max_length=80, default="")),
        migrations.AddField("meetingroom", "title", models.CharField(blank=True, max_length=120, default="")),
        migrations.AddField("meetingroom", "status", models.CharField(choices=[("scheduled", "Scheduled"), ("live", "Live"), ("ended", "Ended")], default="scheduled", max_length=16)),
        migrations.AddField("meetingroom", "started_at", models.DateTimeField(blank=True, null=True)),
        migrations.AddField("meetingroom", "ended_at", models.DateTimeField(blank=True, null=True)),
        migrations.AlterField("meetingparticipant", "joined_at", models.DateTimeField(blank=True, null=True)),
        migrations.AddField("meetingparticipant", "user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="meeting_participations", to=settings.AUTH_USER_MODEL)),
        migrations.AddField("meetingparticipant", "role", models.CharField(choices=[("host", "Host"), ("participant", "Participant")], default="participant", max_length=20)),
        migrations.AddField("meetingparticipant", "is_allowed", models.BooleanField(default=True)),
        migrations.AddField("meetingparticipant", "left_at", models.DateTimeField(blank=True, null=True)),
        migrations.RunPython(populate_meeting_identity, migrations.RunPython.noop),
        migrations.AlterField("meetingroom", "title", models.CharField(blank=True, max_length=120)),
        migrations.AlterField("meetingroom", "code", models.CharField(blank=True, db_index=True, max_length=12, unique=True)),
        migrations.AlterField("meetingroom", "room_name", models.CharField(blank=True, max_length=80, unique=True)),
        migrations.RemoveConstraint("meetingparticipant", "unique_room_peer"),
        migrations.RemoveField("meetingparticipant", "peer_id"),
        migrations.RemoveField("meetingparticipant", "channel_name"),
        migrations.AddConstraint(
            "meetingparticipant",
            models.UniqueConstraint(condition=models.Q(user__isnull=False), fields=("room", "user"), name="unique_user_per_meeting"),
        ),
    ]
