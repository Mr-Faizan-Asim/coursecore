from django.contrib import admin

from .models import Certificate


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = ["code", "learner_name", "course_title", "issued_at", "revoked_at"]
    list_filter = ["revoked_at"]
    search_fields = ["code", "learner_name", "course_title", "user__email"]
    raw_id_fields = ["user", "course"]
    readonly_fields = ["code"]
