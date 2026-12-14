"""
Servicios de reportes (RF14).

``ReporteProceso`` es una clase de servicio: no corresponde a una tabla,
sino que agrupa los cálculos de los indicadores de la Tabla 2 de la
Actividad 4. Se separa de las vistas para poder reutilizarla desde el
panel, desde la pantalla de reportes y desde la exportación a CSV, y para
poder probarla sin pasar por el navegador (CP17).
"""

import csv
from datetime import timedelta

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q

from postulaciones.models import Postulacion
from vacantes.models import Vacante


class ReporteProceso:
    """Indicadores del proceso de selección de una empresa."""

    def __init__(self, empresa):
        self.empresa = empresa

    # ----------------------------------------------------------------- #
    # Consultas base
    # ----------------------------------------------------------------- #
    @property
    def postulaciones(self):
        return Postulacion.objetos.de_empresa(self.empresa)

    @property
    def vacantes(self):
        return Vacante.objetos.de_empresa(self.empresa)

    # ----------------------------------------------------------------- #
    # Indicadores
    # ----------------------------------------------------------------- #
    def postulaciones_por_vacante(self) -> list:
        """Número de hojas de vida recibidas por cada vacante (RF14)."""
        consulta = (
            self.vacantes.annotate(
                total=Count("postulaciones"),
                en_entrevista=Count(
                    "postulaciones",
                    filter=Q(postulaciones__estado=Postulacion.Estado.ENTREVISTA),
                ),
                contratados=Count(
                    "postulaciones",
                    filter=Q(postulaciones__estado=Postulacion.Estado.CONTRATADO),
                ),
            )
            .order_by("-total")
        )
        return list(consulta)

    def distribucion_por_estado(self) -> list:
        """Candidatos en cada etapa del proceso."""
        conteo = {
            fila["estado"]: fila["total"]
            for fila in self.postulaciones.values("estado").annotate(
                total=Count("id")
            )
        }
        total = sum(conteo.values()) or 1
        return [
            {
                "estado": etiqueta,
                "total": conteo.get(valor, 0),
                "porcentaje": round(conteo.get(valor, 0) * 100 / total, 1),
            }
            for valor, etiqueta in Postulacion.Estado.choices
        ]

    def tiempo_promedio_primera_respuesta(self):
        """
        Días promedio entre la llegada de la hoja de vida y el primer
        contacto con el aspirante (indicador 1 de la Tabla 2).
        """
        duracion = ExpressionWrapper(
            F("fecha_primer_contacto") - F("creado_en"), output_field=DurationField()
        )
        promedio = (
            self.postulaciones.filter(fecha_primer_contacto__isnull=False)
            .annotate(espera=duracion)
            .aggregate(valor=Avg("espera"))["valor"]
        )
        return self._a_dias(promedio)

    def tiempo_promedio_cierre(self):
        """Días promedio entre publicar una vacante y cerrarla (indicador 2)."""
        duracion = ExpressionWrapper(
            F("fecha_cierre") - F("fecha_publicacion"), output_field=DurationField()
        )
        promedio = (
            self.vacantes.filter(
                estado=Vacante.Estado.CERRADA,
                fecha_cierre__isnull=False,
                fecha_publicacion__isnull=False,
            )
            .annotate(duracion=duracion)
            .aggregate(valor=Avg("duracion"))["valor"]
        )
        return self._a_dias(promedio)

    def tasa_autorizacion_datos(self) -> float:
        """
        Porcentaje de postulaciones con autorización registrada.

        Verifica el criterio de aceptación 3 y el RNF04: debe ser 100 %.
        """
        total = self.postulaciones.count()
        if not total:
            return 100.0
        autorizadas = self.postulaciones.filter(autoriza_datos=True).count()
        return round(autorizadas * 100 / total, 1)

    def resumen(self) -> dict:
        """Diccionario con todos los indicadores, listo para la plantilla."""
        return {
            "total_vacantes": self.vacantes.count(),
            "vacantes_abiertas": self.vacantes.publicas().count(),
            "total_postulaciones": self.postulaciones.count(),
            "promedio_primera_respuesta": self.tiempo_promedio_primera_respuesta(),
            "promedio_cierre": self.tiempo_promedio_cierre(),
            "tasa_autorizacion": self.tasa_autorizacion_datos(),
            "distribucion": self.distribucion_por_estado(),
            "por_vacante": self.postulaciones_por_vacante(),
        }

    # ----------------------------------------------------------------- #
    # Exportación (RF14)
    # ----------------------------------------------------------------- #
    ENCABEZADOS = [
        "Radicado", "Vacante", "Candidato", "Documento", "Correo",
        "Ciudad", "Experiencia (años)", "Nivel de estudios",
        "Aspiración salarial", "Estado", "Autorizó datos",
        "Fecha de postulación",
    ]

    def filas(self):
        """Genera las filas del archivo CSV una por una (uso eficiente de memoria)."""
        consulta = self.postulaciones.select_related("vacante").recientes()
        for postulacion in consulta.iterator():
            yield [
                postulacion.radicado,
                postulacion.vacante.titulo,
                postulacion.nombre_completo,
                postulacion.documento,
                postulacion.correo,
                postulacion.ciudad,
                postulacion.anios_experiencia,
                postulacion.get_nivel_estudios_display(),
                postulacion.aspiracion_salarial or "",
                postulacion.get_estado_display(),
                "Sí" if postulacion.autoriza_datos else "No",
                postulacion.creado_en.strftime("%Y-%m-%d %H:%M"),
            ]

    def escribir_csv(self, salida) -> None:
        """Escribe el reporte en cualquier objeto con método ``write``."""
        escritor = csv.writer(salida, delimiter=";")
        escritor.writerow(self.ENCABEZADOS)
        for fila in self.filas():
            escritor.writerow(fila)

    # ----------------------------------------------------------------- #
    # Utilidades internas
    # ----------------------------------------------------------------- #
    @staticmethod
    def _a_dias(duracion):
        """Convierte una duración en días con un decimal."""
        if duracion is None:
            return None
        if isinstance(duracion, timedelta):
            return round(duracion.total_seconds() / 86400, 1)
        return round(float(duracion) / 86400, 1)
