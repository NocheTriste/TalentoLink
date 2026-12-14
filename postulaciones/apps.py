from django.apps import AppConfig


class PostulacionesConfig(AppConfig):
    """Postulaciones, estados, entrevistas y notificaciones (RF06 a RF13)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "postulaciones"
    verbose_name = "Postulaciones"
