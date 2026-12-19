from django.contrib import admin

from .models import AuditLog, Employee


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("employee_id", "name", "email", "department", "salary", "status")
    list_filter = ("status", "department")
    search_fields = ("name", "email")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "employee_ref", "action", "message")
    list_filter = ("action",)
