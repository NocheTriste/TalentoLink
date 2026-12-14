from django.apps import AppConfig


class CuentasConfig(AppConfig):
    """Empresas, usuarios y control de acceso (RF01, RF02, RF03)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "cuentas"
    verbose_name = "Cuentas y empresas"
