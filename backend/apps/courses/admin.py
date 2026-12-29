from django.contrib import admin

from .models import Announcement, Category, Course, Enrollment, Lesson, LessonProgress, Module


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ["name"]


class ModuleInline(admin.TabularInline):
    model = Module
    extra = 0
    fields = ["title", "order"]
    show_change_link = True


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ["title", "owner", "category", "level", "status", "created_at"]
    list_filter = ["status", "level", "category"]
    search_fields = ["title", "summary"]
    prepopulated_fields = {"slug": ("title",)}
    autocomplete_fields = ["owner", "instructors"]
    inlines = [ModuleInline]
    date_hierarchy = "created_at"


class LessonInline(admin.StackedInline):
    model = Lesson
    extra = 0
    fields = ["title", "kind", "order", "duration_minutes", "is_preview", "content"]


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ["title", "course", "order"]
    list_filter = ["course"]
    inlines = [LessonInline]


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ["title", "module", "kind", "order", "duration_minutes", "is_preview"]
    list_filter = ["kind", "is_preview", "module__course"]
    search_fields = ["title", "content"]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ["user", "course", "status", "progress", "created_at"]
    list_filter = ["status", "course"]
    search_fields = ["user__email", "course__title"]
    raw_id_fields = ["user", "course"]


@admin.register(LessonProgress)
class LessonProgressAdmin(admin.ModelAdmin):
    list_display = ["enrollment", "lesson", "completed_at"]
    raw_id_fields = ["enrollment", "lesson"]


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ["title", "course", "author", "pinned", "created_at"]
    list_filter = ["pinned", "course"]
    search_fields = ["title", "body"]
