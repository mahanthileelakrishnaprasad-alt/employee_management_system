from rest_framework.routers import DefaultRouter

from .views import AuditLogViewSet, EmployeeViewSet

router = DefaultRouter()
router.register("employees", EmployeeViewSet, basename="employee")
router.register("audit-logs", AuditLogViewSet, basename="audit-log")

urlpatterns = router.urls
