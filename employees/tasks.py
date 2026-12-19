"""Celery tasks for the 'employee became inactive' flow.

Both tasks retry with exponential backoff (5s, 10s, 20s ... capped at 10 min)
up to MAX_RETRIES times. When retries run out, the failure is written to the audit log.
"""
import logging

import requests
from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from .models import AuditLog

logger = logging.getLogger(__name__)

MAX_RETRIES = 5
BACKOFF_SECONDS = 5
MAX_BACKOFF_SECONDS = 600


def _record(event, action, message):
    AuditLog.objects.create(
        employee_ref=event["employee"]["employee_id"],
        action=action,
        message=message[:500],
        metadata={"event_id": event["event_id"]},
    )


def _retry_or_give_up(task, exc, event, failed_action, label):
    attempt = task.request.retries
    if attempt >= task.max_retries:
        logger.error("%s failed permanently for event %s: %s", label, event["event_id"], exc)
        _record(event, failed_action, f"{label} failed after {attempt + 1} attempts: {exc}")
        return
    countdown = min(BACKOFF_SECONDS * (2**attempt), MAX_BACKOFF_SECONDS)
    logger.warning(
        "%s failed for event %s (attempt %s/%s). Retrying in %ss. Error: %s",
        label, event["event_id"], attempt + 1, task.max_retries + 1, countdown, exc,
    )
    raise task.retry(exc=exc, countdown=countdown)


@shared_task(bind=True, max_retries=MAX_RETRIES)
def send_deactivation_email(self, event):
    employee = event["employee"]
    recipients = list(dict.fromkeys(e for e in (employee["email"], settings.HR_NOTIFICATION_EMAIL) if e))
    subject = f"Employee marked inactive: {employee['name']}"
    body = (
        f"Hello,\n\nEmployee {employee['name']} (ID {employee['employee_id']}, "
        f"{employee['department']}) was marked INACTIVE at {event['occurred_at']}.\n\n"
        f"Reference: {event['event_id']}\n"
    )
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=False)
    except Exception as exc:
        return _retry_or_give_up(self, exc, event, AuditLog.Action.EMAIL_FAILED, "Email")
    _record(event, AuditLog.Action.EMAIL_SENT, f"Deactivation email sent to {', '.join(recipients)}.")
    logger.info("Deactivation email sent for event %s", event["event_id"])


@shared_task(bind=True, max_retries=MAX_RETRIES)
def notify_external_system(self, event):
    url = settings.INACTIVE_WEBHOOK_URL
    if not url:
        logger.info("INACTIVE_WEBHOOK_URL not set; skipping external notification.")
        _record(event, AuditLog.Action.WEBHOOK_SKIPPED, "No webhook URL configured.")
        return
    try:
        response = requests.post(
            url,
            json=event,
            headers={"Idempotency-Key": event["event_id"]},
            timeout=settings.WEBHOOK_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except requests.HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else None
        # 4xx (except timeout / too-many-requests) means our request is wrong; retrying will not help.
        if code is not None and 400 <= code < 500 and code not in (408, 429):
            logger.error("External system rejected event %s with %s; not retrying.", event["event_id"], code)
            _record(event, AuditLog.Action.WEBHOOK_FAILED, f"Rejected with HTTP {code}; not retried.")
            return
        return _retry_or_give_up(self, exc, event, AuditLog.Action.WEBHOOK_FAILED, "External notification")
    except requests.RequestException as exc:  # timeout, connection refused, DNS ...
        return _retry_or_give_up(self, exc, event, AuditLog.Action.WEBHOOK_FAILED, "External notification")
    _record(event, AuditLog.Action.WEBHOOK_SENT, f"External system notified (HTTP {response.status_code}).")
    logger.info("External system notified for event %s", event["event_id"])
