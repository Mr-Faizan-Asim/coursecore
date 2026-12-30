"""Issue certificates for courses completed before the feature existed.

python manage.py issue_certificates    # safe to run again
"""

from django.core.management.base import BaseCommand

from apps.certificates.models import Certificate
from apps.certificates.services import issue_certificate
from apps.courses.models import Enrollment


class Command(BaseCommand):
    help = "Issue missing certificates for every completed enrollment."

    def handle(self, *args, **options):
        before = Certificate.objects.count()
        completed = Enrollment.objects.filter(status=Enrollment.Status.COMPLETED)
        for enrollment in completed.select_related("user", "course__owner").iterator():
            issue_certificate(enrollment)
        issued = Certificate.objects.count() - before
        self.stdout.write(self.style.SUCCESS(f"Issued {issued} certificate(s)."))
