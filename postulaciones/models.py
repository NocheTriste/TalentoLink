"""
Modelos del proceso de selección.

Contiene cuatro entidades relacionadas: ``Postulacion`` (la hoja de vida
recibida), ``HistorialEstado`` (la bitácora de cada cambio), ``Entrevista``
(la cita agendada) y ``Notificacion`` (el registro de los correos).
La postulación actúa como objeto raíz: sus métodos ``cambiar_estado`` y
``agendar_entrevista`` crean los registros relacionados y disparan las
notificaciones, de manera que las vistas no manipulan tablas sueltas.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone

from nucleo.models import ConsultaBase, ModeloBase
from nucleo.opciones import Modalidad, NivelEstudios
from nucleo.utilidades import a_hora_local, generar_radicado

from .validadores import ValidadorHojaDeVida


class ConsultaPostulacion(ConsultaBase):
    """Filtros de la bandeja de candidatos (RF08, CP11, CP16)."""

    def de_empresa(self, empresa):
        return self.filter(vacante__empresa=empresa)

    def de_vacante(self, vacante):
        return self.filter(vacante=vacante)

    def por_estado(self, estado):
        return self.filter(estado=estado) if estado else self

    def con_experiencia_minima(self, anios):
        if anios in (None, ""):
            return self
        return self.filter(anios_experiencia__gte=anios)

    def con_nivel_minimo(self, nivel):
        if not nivel:
            return self
        return self.filter(
            nivel_estudios__in=NivelEstudios.iguales_o_superiores(nivel)
        )

    def en_ciudad(self, ciudad):
        return self.filter(ciudad__icontains=ciudad) if ciudad else self

    def hasta_aspiracion(self, tope):
        if tope in (None, ""):
            return self
        return self.filter(aspiracion_salarial__lte=tope)

    def buscar(self, texto):
        if not texto:
            return self
        return self.filter(
            models.Q(nombres__icontains=texto)
            | models.Q(apellidos__icontains=texto)
            | models.Q(documento__icontains=texto)
            | models.Q(radicado__icontains=texto)
        )

    def aplicar_filtros(self, **filtros):
        """
        Encadena todos los filtros de la bandeja en una sola consulta.

        Django construye una única sentencia SQL con las condiciones
        acumuladas, lo que permite cumplir el RNF01 (respuesta en menos de
        tres segundos con 1.000 hojas de vida).
        """
        return (
            self.por_estado(filtros.get("estado"))
            .con_experiencia_minima(filtros.get("experiencia_minima"))
            .con_nivel_minimo(filtros.get("nivel_estudios"))
            .en_ciudad(filtros.get("ciudad"))
            .hasta_aspiracion(filtros.get("aspiracion_maxima"))
            .buscar(filtros.get("texto"))
        )


class Postulacion(ModeloBase):
    """Hoja de vida que un aspirante envía a una vacante (RF06, RF07)."""

    class Estado(models.TextChoices):
        RECIBIDO = "RECIBIDO", "Recibido"
        EN_REVISION = "EN_REVISION", "En revisión"
        ENTREVISTA = "ENTREVISTA", "Entrevista"
        DESCARTADO = "DESCARTADO", "Descartado"
        CONTRATADO = "CONTRATADO", "Contratado"

    class TipoDocumento(models.TextChoices):
        CEDULA = "CC", "Cédula de ciudadanía"
        EXTRANJERIA = "CE", "Cédula de extranjería"
        PASAPORTE = "PA", "Pasaporte"
        PEP = "PEP", "Permiso por protección temporal"

    vacante = models.ForeignKey(
        "vacantes.Vacante", on_delete=models.CASCADE, related_name="postulaciones"
    )
    radicado = models.CharField(max_length=25, unique=True, editable=False)
    nombres = models.CharField(max_length=80)
    apellidos = models.CharField(max_length=80)
    tipo_documento = models.CharField(
        max_length=5, choices=TipoDocumento.choices, default=TipoDocumento.CEDULA
    )
    documento = models.CharField("número de documento", max_length=20, db_index=True)
    correo = models.EmailField("correo electrónico")
    telefono = models.CharField("teléfono", max_length=30)
    ciudad = models.CharField(max_length=80, db_index=True)
    anios_experiencia = models.PositiveSmallIntegerField(
        "años de experiencia", default=0, validators=[MinValueValidator(0)]
    )
    nivel_estudios = models.CharField(
        max_length=15, choices=NivelEstudios.choices, default=NivelEstudios.BACHILLER
    )
    aspiracion_salarial = models.PositiveIntegerField(null=True, blank=True)
    hoja_de_vida = models.FileField(
        "hoja de vida (PDF, máximo 2 MB)",
        upload_to="hojas_de_vida/%Y/%m/",
        validators=[ValidadorHojaDeVida()],
    )
    autoriza_datos = models.BooleanField(
        "autoriza el tratamiento de sus datos personales", default=False
    )
    politica_version = models.CharField(max_length=10, blank=True, editable=False)
    fecha_autorizacion = models.DateTimeField(null=True, blank=True, editable=False)
    estado = models.CharField(
        max_length=15, choices=Estado.choices, default=Estado.RECIBIDO, db_index=True
    )
    fecha_primer_contacto = models.DateTimeField(null=True, blank=True, editable=False)

    objetos = ConsultaPostulacion.as_manager()

    class Meta(ModeloBase.Meta):
        verbose_name = "postulación"
        verbose_name_plural = "postulaciones"
        ordering = ["-creado_en"]
        constraints = [
            models.UniqueConstraint(
                fields=["vacante", "documento"],
                name="postulacion_unica_por_vacante_y_documento",
            )
        ]
        indexes = [
            models.Index(fields=["estado", "anios_experiencia"]),
            models.Index(fields=["nivel_estudios"]),
        ]

    # ----------------------------------------------------------------- #
    # Validación y persistencia
    # ----------------------------------------------------------------- #
    def clean(self):
        """La autorización de datos es obligatoria (RF07, RNF04, CP05)."""
        super().clean()
        if not self.autoriza_datos:
            raise ValidationError(
                {
                    "autoriza_datos": "Debe autorizar el tratamiento de sus datos "
                    "personales para completar la postulación."
                }
            )

    def save(self, *args, **kwargs):
        """Asigna el radicado y registra la fecha y versión de la autorización."""
        if not self.radicado:
            self.radicado = self._radicado_unico()
        if self.autoriza_datos and self.fecha_autorizacion is None:
            self.fecha_autorizacion = timezone.now()
            self.politica_version = settings.TL_POLITICA_VERSION
        super().save(*args, **kwargs)

    @staticmethod
    def _radicado_unico() -> str:
        radicado = generar_radicado()
        while Postulacion.objetos.filter(radicado=radicado).exists():
            radicado = generar_radicado()
        return radicado

    # ----------------------------------------------------------------- #
    # Identificación
    # ----------------------------------------------------------------- #
    @property
    def nombre_completo(self) -> str:
        return f"{self.nombres} {self.apellidos}".strip()

    def etiqueta(self) -> str:
        return f"{self.nombre_completo} - {self.radicado}"

    def get_absolute_url(self) -> str:
        return reverse("postulaciones:candidato", kwargs={"pk": self.pk})

    # ----------------------------------------------------------------- #
    # Reglas del proceso de selección
    # ----------------------------------------------------------------- #
    @property
    def cumple_requisitos(self) -> bool:
        """Verifica el ajuste del aspirante a la vacante (RF09)."""
        experiencia_ok = self.anios_experiencia >= self.vacante.experiencia_minima
        estudios_ok = NivelEstudios.peso(self.nivel_estudios) >= NivelEstudios.peso(
            self.vacante.nivel_estudios
        )
        return experiencia_ok and estudios_ok

    @property
    def entrevista_vigente(self):
        """Última entrevista agendada, si existe (RF11, CP13)."""
        return self.entrevistas.order_by("-fecha_hora").first()

    @property
    def dias_en_proceso(self) -> int:
        fin = self.fecha_primer_contacto or timezone.now()
        return max((fin - self.creado_en).days, 0)

    @transaction.atomic
    def cambiar_estado(self, nuevo_estado, usuario=None, nota=""):
        """
        Mueve la postulación de etapa, deja historial y notifica (RF10, RF12).

        Devuelve el registro de historial creado. La operación es atómica:
        si falla el registro del correo no queda un cambio de estado a medias.
        """
        if nuevo_estado not in self.Estado.values:
            raise ValidationError(f"El estado «{nuevo_estado}» no existe.")
        if nuevo_estado == self.estado:
            raise ValidationError("La postulación ya se encuentra en ese estado.")

        anterior = self.estado
        self.estado = nuevo_estado
        campos = ["estado"]
        if self.fecha_primer_contacto is None and anterior == self.Estado.RECIBIDO:
            self.fecha_primer_contacto = timezone.now()
            campos.append("fecha_primer_contacto")
        self.save(update_fields=campos)

        historial = HistorialEstado.objetos.create(
            postulacion=self,
            estado_anterior=anterior,
            estado_nuevo=nuevo_estado,
            usuario=usuario,
            nota=nota,
        )

        from .servicios import NotificacionCambioEstado

        NotificacionCambioEstado(self).enviar()
        return historial

    @transaction.atomic
    def agendar_entrevista(self, fecha_hora, lugar, modalidad, usuario=None, nota=""):
        """Crea la cita, pasa la postulación a Entrevista y avisa (RF11, CP12)."""
        entrevista = Entrevista.objetos.create(
            postulacion=self,
            fecha_hora=fecha_hora,
            lugar=lugar,
            modalidad=modalidad,
            agendada_por=usuario,
            observaciones=nota,
        )
        if self.estado != self.Estado.ENTREVISTA:
            self.cambiar_estado(self.Estado.ENTREVISTA, usuario=usuario, nota=nota)
        else:
            from .servicios import NotificacionEntrevistaAgendada

            NotificacionEntrevistaAgendada(self).enviar()
        return entrevista

    def registrar_llegada(self):
        """Notifica al aspirante y a la empresa la recepción (RF12, CP07)."""
        from .servicios import (
            NotificacionNuevaPostulacionEmpresa,
            NotificacionPostulacionRecibida,
        )

        NotificacionPostulacionRecibida(self).enviar()
        NotificacionNuevaPostulacionEmpresa(self).enviar()


class HistorialEstado(ModeloBase):
    """Bitácora de los cambios de estado de una postulación (RF10)."""

    postulacion = models.ForeignKey(
        Postulacion, on_delete=models.CASCADE, related_name="historial"
    )
    estado_anterior = models.CharField(max_length=15, choices=Postulacion.Estado.choices)
    estado_nuevo = models.CharField(max_length=15, choices=Postulacion.Estado.choices)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    nota = models.TextField(blank=True)

    class Meta(ModeloBase.Meta):
        verbose_name = "cambio de estado"
        verbose_name_plural = "historial de estados"
        ordering = ["creado_en"]

    def etiqueta(self) -> str:
        return (
            f"{self.get_estado_anterior_display()} → {self.get_estado_nuevo_display()}"
        )


class Entrevista(ModeloBase):
    """Cita agendada con un candidato (RF11)."""

    postulacion = models.ForeignKey(
        Postulacion, on_delete=models.CASCADE, related_name="entrevistas"
    )
    fecha_hora = models.DateTimeField("fecha y hora")
    lugar = models.CharField(max_length=200)
    modalidad = models.CharField(
        max_length=15, choices=Modalidad.choices, default=Modalidad.PRESENCIAL
    )
    agendada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    observaciones = models.TextField(blank=True)

    class Meta(ModeloBase.Meta):
        verbose_name = "entrevista"
        verbose_name_plural = "entrevistas"
        ordering = ["fecha_hora"]

    def clean(self):
        super().clean()
        if self.fecha_hora and self.fecha_hora < timezone.now():
            raise ValidationError(
                {"fecha_hora": "La entrevista no puede agendarse en el pasado."}
            )

    @property
    def fecha_local(self):
        """
        Fecha y hora en la zona de Colombia.

        Corrige el hallazgo de la Actividad 4: la cita se mostraba un día
        antes porque se presentaba en hora universal (CP13).
        """
        return a_hora_local(self.fecha_hora)

    def etiqueta(self) -> str:
        return f"Entrevista del {self.fecha_local:%d/%m/%Y %I:%M %p}"


class Notificacion(ModeloBase):
    """
    Registro de los correos generados por la plataforma (RF12).

    Guardar cada mensaje permite auditar el proceso y mostrar el módulo
    Notificaciones aunque el envío real dependa de un servicio externo.
    """

    class Tipo(models.TextChoices):
        POSTULACION_RECIBIDA = "RECIBIDA", "Postulación recibida"
        NUEVA_POSTULACION = "NUEVA", "Nueva postulación para la empresa"
        CAMBIO_ESTADO = "ESTADO", "Cambio de estado"
        ENTREVISTA = "ENTREVISTA", "Entrevista agendada"

    postulacion = models.ForeignKey(
        Postulacion,
        on_delete=models.CASCADE,
        related_name="notificaciones",
        null=True,
        blank=True,
    )
    tipo = models.CharField(max_length=15, choices=Tipo.choices)
    destinatario = models.EmailField()
    asunto = models.CharField(max_length=200)
    cuerpo = models.TextField()
    enviado = models.BooleanField(default=False)
    detalle_error = models.TextField(blank=True)

    class Meta(ModeloBase.Meta):
        verbose_name = "notificación"
        verbose_name_plural = "notificaciones"
        ordering = ["-creado_en"]

    def etiqueta(self) -> str:
        return f"{self.get_tipo_display()} a {self.destinatario}"
