from django.contrib import admin

from .models import AIJob, TutorMessage, TutorThread


@admin.register(AIJob)
class AIJobAdmin(admin.ModelAdmin):
    list_display = ["id", "kind", "status", "provider", "created_by", "created_at", "finished_at"]
    list_filter = ["kind", "status", "provider"]
    readonly_fields = ["input", "result", "trace", "error", "started_at", "finished_at"]
    raw_id_fields = ["created_by", "course"]


class TutorMessageInline(admin.TabularInline):
    model = TutorMessage
    extra = 0
    fields = ["role", "content", "intent", "created_at"]
    readonly_fields = fields


@admin.register(TutorThread)
class TutorThreadAdmin(admin.ModelAdmin):
    list_display = ["title", "user", "course", "updated_at"]
    list_filter = ["course"]
    raw_id_fields = ["user", "course"]
    inlines = [TutorMessageInline]
