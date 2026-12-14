"""
Modelo de vacantes.

La clase ``Vacante`` concentra el ciclo de vida de una oferta: se publica,
se puede editar, pausar, reanudar y cerrar (RF04). Cada transición es un
método del objeto, de modo que la regla de negocio no queda repartida entre
las vistas y las plantillas, sino encapsulada en el modelo.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from nucleo.models import ConsultaBase, ModeloBase
from nucleo.opciones import Modalidad, NivelEstudios, TipoContrato
from nucleo.utilidades import formato_pesos


class ConsultaVacante(ConsultaBase):
    """Consultas del dominio de vacantes (patrón QuerySet personalizado)."""

    def publicas(self):
        """Vacantes visibles en el portal público (RF05, CP03, CP14)."""
        return self.filter(estado=Vacante.Estado.ABIERTA)

    def de_empresa(self, empresa):
        return self.filter(empresa=empresa)

    def buscar(self, texto: str):
        """Búsqueda por título, ciudad o descripción (RF05)."""
        if not texto:
            return self
        return self.filter(
            models.Q(titulo__icontains=texto)
            | models.Q(ciudad__icontains=texto)
            | models.Q(descripcion__icontains=texto)
        )

    def con_conteo_postulaciones(self):
        return self.annotate(numero_postulaciones=models.Count("postulaciones"))


class Vacante(ModeloBase):
    """Oferta de empleo publicada por una empresa."""

    class Estado(models.TextChoices):
        BORRADOR = "BORRADOR", "Borrador"
        ABIERTA = "ABIERTA", "Abierta"
        PAUSADA = "PAUSADA", "Pausada"
        CERRADA = "CERRADA", "Cerrada"

    empresa = models.ForeignKey(
        "cuentas.Empresa", on_delete=models.CASCADE, related_name="vacantes"
    )
    titulo = models.CharField("título del cargo", max_length=150)
    slug = models.SlugField("enlace propio", max_length=180, unique=True, blank=True)
    descripcion = models.TextField("descripción del cargo")
    requisitos = models.TextField("requisitos", blank=True)
    ciudad = models.CharField(max_length=80)
    modalidad = models.CharField(
        max_length=15, choices=Modalidad.choices, default=Modalidad.PRESENCIAL
    )
    tipo_contrato = models.CharField(
        "tipo de contrato",
        max_length=15,
        choices=TipoContrato.choices,
        default=TipoContrato.TERMINO_FIJO,
    )
    experiencia_minima = models.PositiveSmallIntegerField(
        "experiencia mínima (años)", default=0
    )
    nivel_estudios = models.CharField(
        "nivel de estudios requerido",
        max_length=15,
        choices=NivelEstudios.choices,
        default=NivelEstudios.BACHILLER,
    )
    salario_minimo = models.PositiveIntegerField(null=True, blank=True)
    salario_maximo = models.PositiveIntegerField(null=True, blank=True)
    cupos = models.PositiveSmallIntegerField("número de cupos", default=1)
    estado = models.CharField(
        max_length=10, choices=Estado.choices, default=Estado.ABIERTA, db_index=True
    )
    fecha_publicacion = models.DateTimeField(null=True, blank=True)
    fecha_cierre = models.DateTimeField(null=True, blank=True)
    creada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="vacantes_creadas",
        null=True,
        blank=True,
    )

    objetos = ConsultaVacante.as_manager()

    class Meta(ModeloBase.Meta):
        verbose_name = "vacante"
        verbose_name_plural = "vacantes"
        ordering = ["-fecha_publicacion", "-creado_en"]
        indexes = [models.Index(fields=["estado", "ciudad"])]

    # ----------------------------------------------------------------- #
    # Validación (RF04, CP04)
    # ----------------------------------------------------------------- #
    def clean(self):
        """Valida la coherencia del rango salarial antes de guardar."""
        super().clean()
        if (
            self.salario_minimo is not None
            and self.salario_maximo is not None
            and self.salario_minimo > self.salario_maximo
        ):
            raise ValidationError(
                {
                    "salario_maximo": "El salario máximo debe ser mayor o igual "
                    "que el salario mínimo."
                }
            )

    def save(self, *args, **kwargs):
        """Genera el enlace propio y la fecha de publicación la primera vez."""
        if not self.slug:
            self.slug = self._generar_slug()
        if self.estado == self.Estado.ABIERTA and self.fecha_publicacion is None:
            self.fecha_publicacion = timezone.now()
        super().save(*args, **kwargs)

    def _generar_slug(self) -> str:
        base = slugify(f"{self.titulo}-{self.ciudad}")[:150] or "vacante"
        candidato, consecutivo = base, 1
        while Vacante.objetos.filter(slug=candidato).exists():
            consecutivo += 1
            candidato = f"{base}-{consecutivo}"
        return candidato

    # ----------------------------------------------------------------- #
    # Transiciones de estado (RF04)
    # ----------------------------------------------------------------- #
    def publicar(self) -> None:
        self.estado = self.Estado.ABIERTA
        self.fecha_publicacion = self.fecha_publicacion or timezone.now()
        self.fecha_cierre = None
        self.save(update_fields=["estado", "fecha_publicacion", "fecha_cierre"])

    def pausar(self) -> None:
        """La vacante deja de aparecer en el portal público (CP14)."""
        self.estado = self.Estado.PAUSADA
        self.save(update_fields=["estado"])

    def reanudar(self) -> None:
        self.publicar()

    def cerrar(self) -> None:
        self.estado = self.Estado.CERRADA
        self.fecha_cierre = timezone.now()
        self.save(update_fields=["estado", "fecha_cierre"])

    def aplicar_accion(self, accion: str) -> str:
        """
        Ejecuta la transición solicitada por la vista.

        Centraliza el mapa de acciones permitidas y devuelve el mensaje que
        se mostrará al usuario.
        """
        acciones = {
            "publicar": (self.publicar, "La vacante se publicó en el portal."),
            "pausar": (self.pausar, "La vacante se pausó y ya no es visible."),
            "reanudar": (self.reanudar, "La vacante volvió a estar visible."),
            "cerrar": (self.cerrar, "La vacante se cerró."),
        }
        if accion not in acciones:
            raise ValidationError("Acción no permitida sobre la vacante.")
        metodo, mensaje = acciones[accion]
        metodo()
        return mensaje

    # ----------------------------------------------------------------- #
    # Consultas de apoyo
    # ----------------------------------------------------------------- #
    @property
    def esta_abierta(self) -> bool:
        return self.estado == self.Estado.ABIERTA

    @property
    def rango_salarial(self) -> str:
        if self.salario_minimo and self.salario_maximo:
            return f"{formato_pesos(self.salario_minimo)} a {formato_pesos(self.salario_maximo)}"
        if self.salario_minimo:
            return f"Desde {formato_pesos(self.salario_minimo)}"
        return "Salario a convenir"

    @property
    def dias_abierta(self) -> int:
        inicio = self.fecha_publicacion or self.creado_en
        fin = self.fecha_cierre or timezone.now()
        return max((fin - inicio).days, 0)

    def total_postulaciones(self) -> int:
        return self.postulaciones.count()

    def postulaciones_por_estado(self) -> dict:
        """Distribución de los candidatos de la vacante por estado."""
        conteo = (
            self.postulaciones.values("estado")
            .annotate(total=models.Count("id"))
            .order_by("estado")
        )
        return {fila["estado"]: fila["total"] for fila in conteo}

    def etiqueta(self) -> str:
        return f"{self.titulo} - {self.ciudad}"

    def get_absolute_url(self) -> str:
        return reverse("portal:oferta", kwargs={"slug": self.slug})
