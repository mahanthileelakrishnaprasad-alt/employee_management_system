import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("config")
# Reads every setting that starts with CELERY_ from settings.py
app.config_from_object("django.conf:settings", namespace="CELERY")
# Finds employees/tasks.py automatically
app.autodiscover_tasks()
