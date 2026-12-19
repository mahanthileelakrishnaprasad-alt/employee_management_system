"""Signals for the 'employee becomes INACTIVE' flow (Task 2).

Two small receivers work together:
  1. remember_previous_status (pre_save)  -> reads the OLD status from the database before saving.
  2. handle_status_change     (post_save) -> if the status went ACTIVE -> INACTIVE, write the audit log
                                             and queue the email + external-notification tasks.
tasks.py holds the Celery tasks (with retries). apps.py loads this file.
"""
import logging
import uuid

from django.db import transaction
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone

from .models import AuditLog, Employee
from .tasks import notify_external_system, send_deactivation_email

logger = logging.getLogger(__name__)


@receiver(pre_save, sender=Employee)
def remember_previous_status(sender, instance, raw=False, **kwargs):
    """Store the status that is in the database right now, so post_save can compare."""
    instance._previous_status = None
    if raw or instance.pk is None:  # fixtures (raw) and brand-new employees have no "old" status
        return
    instance._previous_status = (
        Employee.objects.filter(pk=instance.pk).values_list("status", flat=True).first()
    )


@receiver(post_save, sender=Employee)
def handle_status_change(sender, instance, created, raw=False, **kwargs):
    """Runs after every save. Does something only for a real ACTIVE -> INACTIVE change."""
    if raw or created:
        return
    previous = getattr(instance, "_previous_status", None)
    if previous == Employee.Status.INACTIVE or instance.status != Employee.Status.INACTIVE:
        return  # not a new deactivation (status unchanged, or changed to something else)

    event = _build_event(instance)

    # 1. Audit log: written now, so it is in the same transaction as the status change
    #    (views.perform_update wraps the save in transaction.atomic()).
    AuditLog.objects.create(
        employee_ref=instance.employee_id,
        action=AuditLog.Action.EMPLOYEE_DEACTIVATED,
        message=f"Employee '{instance.name}' was marked INACTIVE.",
        metadata={"event_id": event["event_id"], "department": instance.department},
    )
    # 2. Email + external notification: queued only AFTER the commit, so nobody is told about a rolled-back change.
    transaction.on_commit(lambda: _dispatch(event))
    logger.info("Employee %s deactivated; event %s queued", instance.employee_id, event["event_id"])


def _build_event(employee):
    """A small JSON-safe snapshot. Tasks use it instead of re-reading the database."""
    return {
        "event_id": str(uuid.uuid4()),  # lets the receiving system ignore duplicates
        "event_type": "employee.deactivated",
        "occurred_at": timezone.now().isoformat(),
        "employee": {
            "employee_id": employee.employee_id,
            "name": employee.name,
            "email": employee.email,
            "department": employee.department,
        },
    }


def _dispatch(event):
    # Each task is queued separately so one failure never blocks the other.
    for task in (send_deactivation_email, notify_external_system):
        try:
            task.delay(event)
        except Exception:  # e.g. broker is down. The DB change is already committed.
            logger.exception("Could not queue %s for event %s", task.name, event["event_id"])
