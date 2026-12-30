from django.contrib import admin

from .models import Discussion, Reply


@admin.register(Discussion)
class DiscussionAdmin(admin.ModelAdmin):
    list_display = ["title", "course", "author", "pinned", "locked", "last_activity_at"]
    list_filter = ["pinned", "locked", "course"]
    search_fields = ["title", "body", "author__email"]
    raw_id_fields = ["course", "lesson", "author"]


@admin.register(Reply)
class ReplyAdmin(admin.ModelAdmin):
    list_display = ["discussion", "author", "is_answer", "created_at"]
    list_filter = ["is_answer"]
    search_fields = ["body", "author__email"]
    raw_id_fields = ["discussion", "author"]
