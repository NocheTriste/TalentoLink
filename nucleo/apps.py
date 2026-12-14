from django.apps import AppConfig


class NucleoConfig(AppConfig):
    """Configuración de la aplicación de clases base compartidas."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "nucleo"
    verbose_name = "Núcleo"
