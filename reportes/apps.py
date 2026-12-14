from django.apps import AppConfig


class ReportesConfig(AppConfig):
    """Indicadores del proceso y exportación a CSV (RF14)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "reportes"
    verbose_name = "Reportes"
