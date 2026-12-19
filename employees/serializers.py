from rest_framework import serializers

from .models import AuditLog, Employee


class CaseInsensitiveChoiceField(serializers.ChoiceField):
    """Accepts 'active', 'Active' or 'ACTIVE'."""

    def to_internal_value(self, data):
        if isinstance(data, str):
            data = data.strip().upper()
        return super().to_internal_value(data)


class EmployeeSerializer(serializers.ModelSerializer):
    """Full serializer used for create / retrieve / update."""

    status = CaseInsensitiveChoiceField(choices=Employee.Status.choices, required=False)

    class Meta:
        model = Employee
        fields = [
            "employee_id",
            "name",
            "email",
            "department",
            "salary",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["employee_id", "created_at", "updated_at"]

    def validate_name(self, value):
        value = " ".join(value.split())  # trim + collapse spaces
        if len(value) < 2:
            raise serializers.ValidationError("Name must be at least 2 characters long.")
        return value

    def validate_department(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Department cannot be blank.")
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        duplicates = Employee.objects.filter(email__iexact=value)
        if self.instance is not None:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError("An employee with this email already exists.")
        return value

    def validate_salary(self, value):
        if value <= 0:
            raise serializers.ValidationError("Salary must be greater than zero.")
        return value


class EmployeeListSerializer(serializers.ModelSerializer):
    """Lighter serializer for the list endpoint (matches the .only() query)."""

    class Meta:
        model = Employee
        fields = ["employee_id", "name", "email", "department", "salary", "status"]


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = ["id", "employee_ref", "action", "message", "metadata", "created_at"]
        read_only_fields = fields
