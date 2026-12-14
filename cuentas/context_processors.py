"""Datos que todas las plantillas necesitan en el encabezado."""

from django.conf import settings


def datos_empresa(request):
    """Expone la empresa del usuario y la versión de la política de datos."""
    usuario = getattr(request, "user", None)
    empresa = usuario.empresa if (usuario and usuario.is_authenticated) else None
    return {
        "empresa_actual": empresa,
        "politica_version": settings.TL_POLITICA_VERSION,
        "nombre_plataforma": "TalentoLink",
    }
