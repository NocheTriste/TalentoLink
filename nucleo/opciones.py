"""
Catálogos compartidos por varias aplicaciones.

Se declaran como clases ``TextChoices`` para que el valor guardado en la
base de datos, la etiqueta que ve el usuario y las reglas de comparación
vivan en un solo lugar.
"""

from django.db import models


class NivelEstudios(models.TextChoices):
    """Nivel educativo de una vacante o de un aspirante (RF08)."""

    BACHILLER = "BACHILLER", "Bachiller"
    TECNICO = "TECNICO", "Técnico"
    TECNOLOGO = "TECNOLOGO", "Tecnólogo"
    PROFESIONAL = "PROFESIONAL", "Profesional"
    POSGRADO = "POSGRADO", "Especialización o maestría"

    @classmethod
    def jerarquia(cls) -> dict:
        """Peso de cada nivel para poder compararlos entre sí."""
        return {
            cls.BACHILLER: 1,
            cls.TECNICO: 2,
            cls.TECNOLOGO: 3,
            cls.PROFESIONAL: 4,
            cls.POSGRADO: 5,
        }

    @classmethod
    def peso(cls, valor) -> int:
        return cls.jerarquia().get(valor, 0)

    @classmethod
    def iguales_o_superiores(cls, valor) -> list:
        """
        Niveles que cumplen un requisito mínimo.

        Permite que el filtro «nivel profesional» también devuelva a los
        aspirantes con posgrado (RF08, CP11).
        """
        minimo = cls.peso(valor)
        return [
            nivel for nivel, peso in cls.jerarquia().items() if peso >= minimo
        ]


class Modalidad(models.TextChoices):
    PRESENCIAL = "PRESENCIAL", "Presencial"
    HIBRIDA = "HIBRIDA", "Híbrida"
    REMOTA = "REMOTA", "Remota"


class TipoContrato(models.TextChoices):
    TERMINO_FIJO = "FIJO", "Término fijo"
    TERMINO_INDEFINIDO = "INDEFINIDO", "Término indefinido"
    OBRA_LABOR = "OBRA", "Obra o labor"
    PRESTACION = "PRESTACION", "Prestación de servicios"
    APRENDIZAJE = "APRENDIZAJE", "Contrato de aprendizaje"
