from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class Employee(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"

    # "Employee ID" from the assessment = the primary key.
    employee_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    department = models.CharField(max_length=100, db_index=True)
    salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["employee_id"]
        indexes = [models.Index(fields=["name"])]

    def __str__(self):
        return f"{self.employee_id} - {self.name}"


class AuditLog(models.Model):
    """Append-only record of important events.

    `employee_ref` is a plain integer (not a ForeignKey) on purpose: the audit
    trail must survive even if the employee row is deleted later.
    """

    class Action(models.TextChoices):
        EMPLOYEE_DEACTIVATED = "EMPLOYEE_DEACTIVATED", "Employee deactivated"
        EMAIL_SENT = "EMAIL_SENT", "Email sent"
        EMAIL_FAILED = "EMAIL_FAILED", "Email failed (retries exhausted)"
        WEBHOOK_SENT = "WEBHOOK_SENT", "External system notified"
        WEBHOOK_FAILED = "WEBHOOK_FAILED", "External notification failed"
        WEBHOOK_SKIPPED = "WEBHOOK_SKIPPED", "External notification skipped (no URL configured)"

    employee_ref = models.PositiveIntegerField(db_index=True)
    action = models.CharField(max_length=30, choices=Action.choices)
    message = models.CharField(max_length=500)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.action} (employee {self.employee_ref})"
