from django.apps import AppConfig


class EmployeesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "employees"

    def ready(self):
        # Django only loads signals.py if it is imported here. Without this line the signals never fire.
        from . import signals  # noqa: F401
