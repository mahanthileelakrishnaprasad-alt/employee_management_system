import logging

from django.db import transaction
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter

from .models import AuditLog, Employee
from .serializers import AuditLogSerializer, EmployeeListSerializer, EmployeeSerializer

logger = logging.getLogger(__name__)

LIST_FIELDS = ["employee_id", "name", "email", "department", "salary", "status"]


class EmployeeViewSet(viewsets.ModelViewSet):
    """
    list     GET    /api/employees/          (search, filter, sort, paginate)
    create   POST   /api/employees/
    retrieve GET    /api/employees/{id}/
    update   PUT    /api/employees/{id}/
    partial  PATCH  /api/employees/{id}/
    destroy  DELETE /api/employees/{id}/
    """

    serializer_class = EmployeeSerializer
    lookup_field = "employee_id"
    lookup_value_regex = r"\d+"

    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["name"]  # ?search=john
    ordering_fields = ["employee_id", "name", "department", "salary", "created_at"]
    ordering = ["employee_id"]  # default order (also keeps pagination stable)

    def get_serializer_class(self):
        return EmployeeListSerializer if self.action == "list" else EmployeeSerializer

    def get_queryset(self):
        queryset = Employee.objects.all()
        if self.action != "list":
            return queryset

        # Query optimisation: the list only fetches the columns it actually returns.
        queryset = queryset.only(*LIST_FIELDS)

        department = self.request.query_params.get("department")
        if department:
            queryset = queryset.filter(department__iexact=department.strip())

        status_param = self.request.query_params.get("status")
        if status_param:
            status_value = status_param.strip().upper()
            if status_value not in Employee.Status.values:
                raise ValidationError(
                    {"status": [f"Must be one of: {', '.join(Employee.Status.values)}."]}
                )
            queryset = queryset.filter(status=status_value)
        return queryset

    def perform_create(self, serializer):
        employee = serializer.save()
        logger.info("Employee created: id=%s email=%s", employee.employee_id, employee.email)

    def perform_update(self, serializer):
        # atomic(): the status change and the audit log written by signals.py are saved together or not at all.
        with transaction.atomic():
            employee = serializer.save()
        logger.info("Employee updated: id=%s", employee.employee_id)

    def perform_destroy(self, instance):
        employee_id = instance.employee_id
        instance.delete()
        logger.info("Employee deleted: id=%s", employee_id)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only view of the audit trail. Optional filter: ?employee_id=3"""

    serializer_class = AuditLogSerializer

    def get_queryset(self):
        queryset = AuditLog.objects.all()
        employee_id = self.request.query_params.get("employee_id")
        if employee_id:
            if not employee_id.isdigit():
                raise ValidationError({"employee_id": ["Must be a number."]})
            queryset = queryset.filter(employee_ref=int(employee_id))
        return queryset
