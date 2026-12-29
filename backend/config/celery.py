"""Celery application.

Workers are started with ``celery -A config worker`` and the scheduler with
``celery -A config beat``. Tasks are auto-discovered from every installed app's
``tasks.py`` module.
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

app = Celery("coursecore")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
