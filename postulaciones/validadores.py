"""
Validación de la hoja de vida cargada por el aspirante.

Responde al RNF03 y al riesgo R9 (carga de archivos): solo se aceptan
archivos con extensión .pdf, con la firma interna ``%PDF`` y con un tamaño
máximo de 2 MB. Se implementa como una clase invocable y
``@deconstructible`` para que Django pueda serializarla en las migraciones.
"""

from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible


@deconstructible
class ValidadorHojaDeVida:
    """Valida extensión, firma interna y tamaño del archivo (CP06)."""

    FIRMA_PDF = b"%PDF"

    def __init__(self, extensiones=None, maximo_mb=None):
        self.extensiones = extensiones or settings.TL_EXTENSIONES_HOJA_VIDA
        self.maximo_mb = maximo_mb or settings.TL_MAX_HOJA_VIDA_MB

    @property
    def maximo_bytes(self) -> int:
        return self.maximo_mb * 1024 * 1024

    def __call__(self, archivo):
        self._validar_extension(archivo)
        self._validar_tamano(archivo)
        self._validar_firma(archivo)

    # ----------------------------------------------------------------- #
    # Validaciones individuales
    # ----------------------------------------------------------------- #
    def _validar_extension(self, archivo) -> None:
        extension = Path(archivo.name).suffix.lower()
        if extension not in self.extensiones:
            raise ValidationError(
                "La hoja de vida debe ser un archivo PDF. "
                f"El archivo recibido tiene extensión «{extension or 'sin extensión'}»."
            )

    def _validar_tamano(self, archivo) -> None:
        if archivo.size > self.maximo_bytes:
            tamano = archivo.size / (1024 * 1024)
            raise ValidationError(
                f"El archivo pesa {tamano:.1f} MB y el máximo permitido es "
                f"{self.maximo_mb} MB."
            )

    def _validar_firma(self, archivo) -> None:
        """Lee los primeros bytes para comprobar que el contenido sea un PDF."""
        posicion = archivo.tell() if hasattr(archivo, "tell") else 0
        archivo.seek(0)
        encabezado = archivo.read(4)
        archivo.seek(posicion)
        if encabezado != self.FIRMA_PDF:
            raise ValidationError(
                "El contenido del archivo no corresponde a un PDF válido."
            )

    def __eq__(self, otro):
        return (
            isinstance(otro, ValidadorHojaDeVida)
            and self.extensiones == otro.extensiones
            and self.maximo_mb == otro.maximo_mb
        )
