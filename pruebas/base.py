"""
Utilidades compartidas por las pruebas automatizadas.

Centraliza la creación de la empresa, los usuarios y las vacantes de
prueba, además de la generación de archivos PDF válidos e inválidos. Al
heredar de ``CasoBase`` cada módulo de pruebas obtiene el mismo escenario
sin repetir código.
"""

import tempfile
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from cuentas.models import Empresa, Usuario
from nucleo.opciones import NivelEstudios
from nucleo.pdf import generar_pdf
from postulaciones.models import Postulacion
from vacantes.models import Vacante

MEDIA_TEMPORAL = tempfile.mkdtemp(prefix="talentolink_pruebas_")

CLAVE_VALIDA = "Andina2026clave"


def archivo_pdf(nombre="hoja_de_vida.pdf", kilobytes=None) -> SimpleUploadedFile:
    """Devuelve un PDF válido; si se indica tamaño, lo rellena hasta pesarlo."""
    contenido = generar_pdf(["Hoja de vida de prueba"])
    if kilobytes:
        relleno = b"\n%% " + b"0" * (kilobytes * 1024)
        contenido = contenido + relleno
    return SimpleUploadedFile(nombre, contenido, content_type="application/pdf")


def archivo_no_pdf(nombre="hoja_de_vida.docx") -> SimpleUploadedFile:
    """Archivo que no es PDF, para verificar el RNF03 (CP06)."""
    return SimpleUploadedFile(
        nombre, b"PK\x03\x04 contenido que no es un PDF", content_type="application/msword"
    )


def archivo_pdf_falso() -> SimpleUploadedFile:
    """Archivo con extensión .pdf pero sin la firma interna %PDF (CP06)."""
    return SimpleUploadedFile(
        "falso.pdf", b"Esto no es un PDF", content_type="application/pdf"
    )


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL)
class CasoBase(TestCase):
    """Escenario común: una empresa con dos usuarios y tres vacantes."""

    @classmethod
    def setUpTestData(cls):
        cls.empresa = Empresa.objetos.create(
            nombre="Comercializadora Andina S.A.S.",
            nit="900.123.456-7",
            sector=Empresa.Sector.COMERCIO,
            ciudad="Bogotá",
            correo_contacto="talentohumano@andina.co",
        )
        cls.administrador = Usuario.objetos.create_user(
            correo="admin@andina.co",
            password=CLAVE_VALIDA,
            nombres="Erolin Yedicza",
            apellidos="Angel Lemus",
            empresa=cls.empresa,
            rol=Usuario.Rol.ADMINISTRADOR,
        )
        cls.reclutador = Usuario.objetos.create_user(
            correo="reclutador@andina.co",
            password=CLAVE_VALIDA,
            nombres="Andrés Felipe",
            apellidos="Campo Serna",
            empresa=cls.empresa,
            rol=Usuario.Rol.RECLUTADOR,
        )
        cls.vacante = Vacante.objetos.create(
            empresa=cls.empresa,
            titulo="Auxiliar contable",
            descripcion="Causación de facturas y conciliaciones bancarias.",
            ciudad="Bogotá",
            experiencia_minima=2,
            nivel_estudios=NivelEstudios.TECNOLOGO,
            salario_minimo=1800000,
            salario_maximo=2300000,
            creada_por=cls.administrador,
        )
        cls.vacante_pausada = Vacante.objetos.create(
            empresa=cls.empresa,
            titulo="Auxiliar de bodega",
            descripcion="Alistamiento de pedidos e inventarios.",
            ciudad="Cali",
            estado=Vacante.Estado.PAUSADA,
            creada_por=cls.administrador,
        )

    # ----------------------------------------------------------------- #
    def crear_postulacion(self, **extra) -> Postulacion:
        """Crea una postulación válida con los datos mínimos."""
        datos = {
            "vacante": self.vacante,
            "nombres": "Laura",
            "apellidos": "Ramírez Gómez",
            "documento": "1020304050",
            "correo": "laura@correo.com",
            "telefono": "3101234567",
            "ciudad": "Bogotá",
            "anios_experiencia": 3,
            "nivel_estudios": NivelEstudios.PROFESIONAL,
            "aspiracion_salarial": 2000000,
            "autoriza_datos": True,
        }
        datos.update(extra)
        postulacion = Postulacion(**datos)
        postulacion.hoja_de_vida.save(
            "hv.pdf", archivo_pdf(), save=False
        )
        postulacion.save()
        return postulacion

    def datos_postulacion(self, **extra) -> dict:
        """Diccionario con los datos del formulario público de postulación."""
        datos = {
            "nombres": "Laura",
            "apellidos": "Ramírez Gómez",
            "tipo_documento": Postulacion.TipoDocumento.CEDULA,
            "documento": "1020304050",
            "correo": "laura@correo.com",
            "telefono": "3101234567",
            "ciudad": "Bogotá",
            "anios_experiencia": 3,
            "nivel_estudios": NivelEstudios.PROFESIONAL,
            "aspiracion_salarial": 2000000,
            "hoja_de_vida": archivo_pdf(),
            "autoriza_datos": "on",
        }
        datos.update(extra)
        return datos

    def ingresar_como(self, usuario) -> None:
        """Inicia sesión en el cliente de pruebas."""
        self.client.force_login(usuario, backend="cuentas.backends.BackendCorreo")

    @staticmethod
    def manana(dias=3, hora=9):
        """Fecha y hora futura en la zona horaria de Colombia."""
        futuro = timezone.localtime(timezone.now()) + timedelta(days=dias)
        return futuro.replace(hour=hora, minute=0, second=0, microsecond=0)
