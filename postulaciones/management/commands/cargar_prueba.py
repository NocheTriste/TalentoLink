"""
Carga masiva de hojas de vida para verificar el RNF01.

El criterio de aceptación 2 exige que la bandeja de candidatos responda en
menos de tres segundos con 1.000 hojas de vida. Este comando crea ese
volumen de datos y mide el tiempo de la consulta con filtros (CP16).

Uso:
    python manage.py cargar_prueba --cantidad 1000
"""

import random
import time

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from nucleo.opciones import NivelEstudios
from nucleo.pdf import generar_pdf
from nucleo.utilidades import generar_radicado
from postulaciones.models import Postulacion
from vacantes.models import Vacante

CIUDADES = ["Bogotá", "Medellín", "Cali", "Barranquilla", "Cúcuta", "Ibagué"]


class Command(BaseCommand):
    help = "Crea hojas de vida de prueba y mide el tiempo de los filtros (RNF01, CP16)."

    def add_arguments(self, parser):
        parser.add_argument("--cantidad", type=int, default=1000)
        parser.add_argument(
            "--vacante",
            type=int,
            default=None,
            help="Identificador de la vacante que recibirá las hojas de vida.",
        )

    def handle(self, *args, **opciones):
        vacante = self._obtener_vacante(opciones["vacante"])
        cantidad = opciones["cantidad"]

        ruta = self._archivo_compartido()
        inicio = time.perf_counter()
        lote = [
            self._construir(vacante, ruta, numero)
            for numero in range(cantidad)
        ]
        Postulacion.objetos.bulk_create(lote, batch_size=200)
        segundos = time.perf_counter() - inicio
        self.stdout.write(
            f"{cantidad} hojas de vida creadas en {segundos:.2f} s "
            f"para la vacante «{vacante.titulo}»."
        )
        self._medir_filtros(vacante)

    # ----------------------------------------------------------------- #
    def _obtener_vacante(self, identificador) -> Vacante:
        if identificador:
            vacante = Vacante.objetos.filter(pk=identificador).first()
        else:
            vacante = Vacante.objetos.publicas().first()
        if vacante is None:
            raise CommandError(
                "No hay vacantes disponibles. Ejecute primero: python manage.py semilla"
            )
        return vacante

    def _archivo_compartido(self) -> str:
        """Guarda una sola hoja de vida y la reutiliza en todo el lote."""
        ruta = "hojas_de_vida/pruebas/lote_de_prueba.pdf"
        if not default_storage.exists(ruta):
            contenido = generar_pdf(
                ["Hoja de vida de prueba para la verificacion del RNF01."],
                titulo="Hoja de vida de prueba",
            )
            default_storage.save(ruta, ContentFile(contenido))
        return ruta

    def _construir(self, vacante, ruta, numero) -> Postulacion:
        documento = f"9{numero:09d}"
        return Postulacion(
            vacante=vacante,
            radicado=generar_radicado("PR") + f"-{numero}",
            nombres=f"Candidato{numero}",
            apellidos="De Prueba",
            documento=documento,
            correo=f"prueba{numero}@correo.com",
            telefono="3000000000",
            ciudad=random.choice(CIUDADES),
            anios_experiencia=random.randint(0, 12),
            nivel_estudios=random.choice(list(NivelEstudios)),
            aspiracion_salarial=random.randrange(1_400_000, 6_000_000, 50_000),
            hoja_de_vida=ruta,
            autoriza_datos=True,
            politica_version=settings.TL_POLITICA_VERSION,
            fecha_autorizacion=timezone.now(),
            estado=Postulacion.Estado.RECIBIDO,
        )

    def _medir_filtros(self, vacante) -> None:
        inicio = time.perf_counter()
        total = (
            Postulacion.objetos.de_empresa(vacante.empresa)
            .aplicar_filtros(
                experiencia_minima=3, nivel_estudios=NivelEstudios.PROFESIONAL
            )
            .count()
        )
        milisegundos = (time.perf_counter() - inicio) * 1000
        self.stdout.write(
            f"Filtro por experiencia y estudios: {total} resultados en "
            f"{milisegundos:.1f} ms (límite del RNF01: 3.000 ms)."
        )
