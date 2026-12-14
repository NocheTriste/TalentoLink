"""
Clases base del dominio de TalentoLink.

Este módulo concentra la *abstracción* del modelo de datos: toda entidad del
sistema hereda de ``ModeloBase``, que aporta la auditoría mínima (fecha de
creación y de última modificación) y utilidades comunes. Con esto se evita
repetir los mismos campos en cada modelo (principio DRY) y se garantiza que
todas las tablas tengan la misma trazabilidad.
"""

from django.db import models
from django.utils import timezone


class ConsultaBase(models.QuerySet):
    """Consultas reutilizables por cualquier modelo que herede de ModeloBase."""

    def recientes(self):
        """Devuelve los registros ordenados de la creación más nueva a la más antigua."""
        return self.order_by("-creado_en")

    def creados_desde(self, fecha):
        """Filtra los registros creados a partir de ``fecha`` (inclusive)."""
        return self.filter(creado_en__gte=fecha)


class ModeloBase(models.Model):
    """
    Clase abstracta de la que heredan todas las entidades del sistema.

    Al declararse abstracta no genera tabla propia: Django copia sus campos
    en cada modelo hijo. Es el mecanismo de *herencia* del ORM.
    """

    creado_en = models.DateTimeField(
        "creado en", default=timezone.now, editable=False, db_index=True
    )
    actualizado_en = models.DateTimeField("actualizado en", auto_now=True)

    objetos = ConsultaBase.as_manager()

    class Meta:
        abstract = True
        ordering = ["-creado_en"]

    # ----------------------------------------------------------------- #
    # Comportamiento común
    # ----------------------------------------------------------------- #
    def etiqueta(self) -> str:
        """
        Representación corta de la entidad.

        Los modelos hijos la sobrescriben: es el punto de *polimorfismo* que
        usan las plantillas y los registros de notificaciones para describir
        cualquier objeto sin conocer su clase concreta.
        """
        return f"{self._meta.verbose_name} #{self.pk}"

    @property
    def dias_desde_creacion(self) -> int:
        """Días transcurridos desde que se creó el registro."""
        return (timezone.now() - self.creado_en).days

    def __str__(self) -> str:
        return self.etiqueta()
