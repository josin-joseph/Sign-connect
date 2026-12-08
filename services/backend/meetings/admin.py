from django.contrib import admin

from .models import MeetingParticipant, MeetingRoom


class MeetingParticipantInline(admin.TabularInline):
    model = MeetingParticipant
    extra = 0
    fields = ("user", "display_name", "role", "is_allowed", "joined_at", "left_at")
    readonly_fields = ("joined_at", "left_at")


@admin.register(MeetingRoom)
class MeetingRoomAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "host", "status", "created_at", "expires_at")
    list_filter = ("status", "created_at")
    search_fields = ("code", "title", "host__email", "host__full_name")
    readonly_fields = ("id", "room_name", "created_at", "started_at", "ended_at")
    inlines = (MeetingParticipantInline,)


@admin.register(MeetingParticipant)
class MeetingParticipantAdmin(admin.ModelAdmin):
    list_display = ("display_name", "room", "user", "role", "is_allowed", "joined_at", "left_at")
    list_filter = ("role", "is_allowed")
    search_fields = ("display_name", "room__code", "user__email")
    readonly_fields = ("joined_at", "left_at")
