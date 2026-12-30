from rest_framework import serializers

from .models import Certificate


class CertificateSerializer(serializers.ModelSerializer):
    """Full view for the learner and the course's staff."""

    course = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    is_valid = serializers.BooleanField(read_only=True)

    class Meta:
        model = Certificate
        fields = [
            "code",
            "course",
            "course_title",
            "learner_name",
            "instructor_name",
            "lesson_count",
            "total_minutes",
            "issued_at",
            "is_valid",
            "revoked_at",
            "revoked_reason",
        ]
        read_only_fields = fields


class PublicCertificateSerializer(serializers.ModelSerializer):
    """What anyone holding the code may see: no email, ids or revocation reason."""

    is_valid = serializers.BooleanField(read_only=True)

    class Meta:
        model = Certificate
        fields = [
            "code",
            "course_title",
            "learner_name",
            "instructor_name",
            "lesson_count",
            "total_minutes",
            "issued_at",
            "is_valid",
            "revoked_at",
        ]
        read_only_fields = fields


class RevokeSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300)
