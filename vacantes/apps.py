from django.apps import AppConfig


class VacantesConfig(AppConfig):
    """Publicación y ciclo de vida de las vacantes (RF04, RF05)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "vacantes"
    verbose_name = "Vacantes"
