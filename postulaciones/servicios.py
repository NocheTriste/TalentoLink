"""
Servicios de notificación.

Este módulo es el ejemplo más claro de polimorfismo en el proyecto: la
clase abstracta ``ServicioNotificacion`` define el procedimiento de envío
(patrón método plantilla) y cada subclase solo decide el destinatario, el
asunto y el cuerpo del mensaje. Las vistas y los modelos invocan siempre
``enviar()`` sin conocer la clase concreta (RF12).
"""

import logging
from abc import ABC, abstractmethod

from django.conf import settings
from django.core.mail import send_mail

from nucleo.utilidades import a_hora_local

from .models import Notificacion

registro = logging.getLogger("talentolink")


class ServicioNotificacion(ABC):
    """Plantilla común para todos los avisos por correo del sistema."""

    tipo: str = Notificacion.Tipo.CAMBIO_ESTADO

    def __init__(self, postulacion):
        self.postulacion = postulacion

    # ----------------------------------------------------------------- #
    # Datos de contexto compartidos
    # ----------------------------------------------------------------- #
    @property
    def vacante(self):
        return self.postulacion.vacante

    @property
    def empresa(self):
        return self.vacante.empresa

    @property
    def firma(self) -> str:
        return (
            f"\n\n{self.empresa.nombre}\n"
            f"Mensaje generado automáticamente por TalentoLink. "
            f"No responda a este correo."
        )

    # ----------------------------------------------------------------- #
    # Partes que define cada subclase
    # ----------------------------------------------------------------- #
    @abstractmethod
    def destinatario(self) -> str:
        """Correo al que se dirige el mensaje."""

    @abstractmethod
    def asunto(self) -> str:
        """Asunto del correo."""

    @abstractmethod
    def mensaje(self) -> str:
        """Cuerpo del correo sin la firma."""

    # ----------------------------------------------------------------- #
    # Procedimiento invariable (método plantilla)
    # ----------------------------------------------------------------- #
    def enviar(self) -> Notificacion:
        """Envía el correo y deja el registro en el módulo Notificaciones."""
        notificacion = Notificacion(
            postulacion=self.postulacion,
            tipo=self.tipo,
            destinatario=self.destinatario(),
            asunto=self.asunto(),
            cuerpo=self.mensaje() + self.firma,
        )
        try:
            send_mail(
                subject=notificacion.asunto,
                message=notificacion.cuerpo,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[notificacion.destinatario],
                fail_silently=False,
            )
            notificacion.enviado = True
        except Exception as error:  # el proceso no se interrumpe por el correo
            notificacion.enviado = False
            notificacion.detalle_error = str(error)
            registro.warning("No se pudo enviar la notificación: %s", error)
        notificacion.save()
        return notificacion


class NotificacionPostulacionRecibida(ServicioNotificacion):
    """Confirma al aspirante la recepción y le entrega el radicado (RF06)."""

    tipo = Notificacion.Tipo.POSTULACION_RECIBIDA

    def destinatario(self) -> str:
        return self.postulacion.correo

    def asunto(self) -> str:
        return f"Recibimos su hoja de vida - radicado {self.postulacion.radicado}"

    def mensaje(self) -> str:
        return (
            f"Hola {self.postulacion.nombres}:\n\n"
            f"Recibimos su postulación a la vacante «{self.vacante.titulo}» "
            f"en {self.vacante.ciudad}.\n"
            f"Su número de radicado es {self.postulacion.radicado}. "
            f"Consérvelo para consultar el avance de su proceso con su "
            f"número de documento."
        )


class NotificacionNuevaPostulacionEmpresa(ServicioNotificacion):
    """Avisa a la empresa que llegó una hoja de vida nueva (RF12)."""

    tipo = Notificacion.Tipo.NUEVA_POSTULACION

    def destinatario(self) -> str:
        return self.empresa.correo_contacto

    def asunto(self) -> str:
        return f"Nueva postulación para «{self.vacante.titulo}»"

    def mensaje(self) -> str:
        ajuste = "cumple" if self.postulacion.cumple_requisitos else "no cumple"
        return (
            f"{self.postulacion.nombre_completo} se postuló a la vacante "
            f"«{self.vacante.titulo}».\n"
            f"Experiencia: {self.postulacion.anios_experiencia} años. "
            f"Estudios: {self.postulacion.get_nivel_estudios_display()}.\n"
            f"Según los requisitos publicados, el aspirante {ajuste} con el "
            f"perfil solicitado.\n"
            f"Radicado: {self.postulacion.radicado}."
        )


class NotificacionCambioEstado(ServicioNotificacion):
    """Informa al aspirante el avance de su proceso (RF10, RF12, CP12)."""

    tipo = Notificacion.Tipo.CAMBIO_ESTADO

    textos = {
        "EN_REVISION": "Su hoja de vida está en revisión por el equipo de selección.",
        "ENTREVISTA": "¡Buenas noticias! Fue preseleccionado para una entrevista.",
        "DESCARTADO": (
            "En esta ocasión su perfil no continúa en el proceso. "
            "Agradecemos su interés y conservaremos su hoja de vida."
        ),
        "CONTRATADO": "¡Felicitaciones! Fue seleccionado para el cargo.",
        "RECIBIDO": "Su postulación volvió a la bandeja de hojas de vida recibidas.",
    }

    def destinatario(self) -> str:
        return self.postulacion.correo

    def asunto(self) -> str:
        return (
            f"Actualización de su proceso - {self.vacante.titulo} "
            f"({self.postulacion.get_estado_display()})"
        )

    def mensaje(self) -> str:
        detalle = self.textos.get(self.postulacion.estado, "")
        texto = (
            f"Hola {self.postulacion.nombres}:\n\n"
            f"El estado de su postulación a «{self.vacante.titulo}» cambió a "
            f"{self.postulacion.get_estado_display()}.\n{detalle}"
        )
        entrevista = self.postulacion.entrevista_vigente
        if self.postulacion.estado == "ENTREVISTA" and entrevista:
            texto += (
                f"\n\nFecha: {entrevista.fecha_local:%d/%m/%Y} a las "
                f"{entrevista.fecha_local:%I:%M %p} (hora de Colombia).\n"
                f"Lugar: {entrevista.lugar} "
                f"({entrevista.get_modalidad_display()})."
            )
        texto += f"\n\nRadicado: {self.postulacion.radicado}."
        return texto


class NotificacionEntrevistaAgendada(ServicioNotificacion):
    """Reenvía los datos de la cita cuando se reprograma (RF11)."""

    tipo = Notificacion.Tipo.ENTREVISTA

    def destinatario(self) -> str:
        return self.postulacion.correo

    def asunto(self) -> str:
        return f"Entrevista agendada - {self.vacante.titulo}"

    def mensaje(self) -> str:
        entrevista = self.postulacion.entrevista_vigente
        momento = a_hora_local(entrevista.fecha_hora)
        return (
            f"Hola {self.postulacion.nombres}:\n\n"
            f"Su entrevista para «{self.vacante.titulo}» quedó agendada para el "
            f"{momento:%d/%m/%Y} a las {momento:%I:%M %p} (hora de Colombia).\n"
            f"Lugar: {entrevista.lugar} ({entrevista.get_modalidad_display()})."
        )
