"""Rutas raíz del proyecto TalentoLink."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("vacantes.urls_portal")),      # portal público (RF05)
    path("cuentas/", include("cuentas.urls")),      # RF01, RF02, RF03
    path("vacantes/", include("vacantes.urls")),    # RF04
    path("postulaciones/", include("postulaciones.urls")),  # RF06 a RF13
    path("reportes/", include("reportes.urls")),    # RF14
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
