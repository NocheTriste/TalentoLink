"""Funciones auxiliares sin estado, compartidas por varias aplicaciones."""

import random
import string
from datetime import datetime

from django.utils import timezone


def generar_radicado(prefijo: str = "TL") -> str:
    """
    Construye un número de radicado único y legible para una postulación.

    Formato: ``TL-AAAAMMDD-XXXXX`` (RF06, RF13). La parte aleatoria usa
    letras y dígitos en mayúscula para que el aspirante pueda dictarlo
    por teléfono sin ambigüedad.
    """
    alfabeto = string.ascii_uppercase + string.digits
    aleatorio = "".join(random.choices(alfabeto, k=5))
    return f"{prefijo}-{timezone.localdate():%Y%m%d}-{aleatorio}"


def a_hora_local(momento: datetime) -> datetime:
    """
    Convierte una fecha y hora almacenada en UTC a la hora de Colombia.

    Corrige el hallazgo de la Actividad 4: la fecha de la entrevista se
    mostraba un día antes porque se presentaba en hora universal (CP13).
    """
    if momento is None:
        return None
    if timezone.is_naive(momento):
        momento = timezone.make_aware(momento, timezone.get_current_timezone())
    return timezone.localtime(momento)


def formato_pesos(valor) -> str:
    """Presenta un valor numérico como pesos colombianos ($ 1.500.000)."""
    if valor is None:
        return "No publicado"
    return "$ {:,.0f}".format(valor).replace(",", ".")
