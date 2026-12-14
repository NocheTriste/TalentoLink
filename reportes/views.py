"""Vistas de reportes y exportación (RF14)."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import StreamingHttpResponse
from django.utils import timezone
from django.views.generic import TemplateView, View

from .servicios import ReporteProceso


class ReportesView(LoginRequiredMixin, TemplateView):
    """Pantalla de indicadores del proceso de selección (CP17)."""

    template_name = "reportes/reportes.html"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        reporte = ReporteProceso(self.request.user.empresa)
        contexto.update(reporte.resumen())
        contexto["empresa"] = self.request.user.empresa
        return contexto


class EscritorSimple:
    """Objeto con método ``write`` que devuelve lo escrito (para streaming)."""

    def write(self, valor):
        return valor


class ExportarCSVView(LoginRequiredMixin, View):
    """
    Descarga del reporte en CSV (RF14).

    Usa ``StreamingHttpResponse`` para que el archivo se genere por filas y
    no se cargue completo en memoria, incluso con miles de postulaciones.
    """

    def get(self, request, *args, **kwargs):
        import csv

        reporte = ReporteProceso(request.user.empresa)
        escritor = csv.writer(EscritorSimple(), delimiter=";")

        def contenido():
            yield "﻿"  # marca para que Excel reconozca los acentos
            yield escritor.writerow(reporte.ENCABEZADOS)
            for fila in reporte.filas():
                yield escritor.writerow(fila)

        nombre = f"postulaciones_{timezone.localdate():%Y%m%d}.csv"
        respuesta = StreamingHttpResponse(contenido(), content_type="text/csv")
        respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
        return respuesta
