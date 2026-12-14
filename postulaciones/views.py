"""
Vistas del proceso de selección.

Abarca la postulación pública (RF06, RF07), la bandeja de candidatos con
filtros (RF08), el detalle del candidato (RF09), el cambio de estado y el
agendamiento de entrevistas (RF10, RF11), el registro de notificaciones
(RF12) y la consulta del proceso por el aspirante (RF13).
"""

import time

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.generic import DetailView, FormView, ListView, TemplateView, View

from nucleo.mixins import EmpresaMixin
from vacantes.models import Vacante

from .forms import (
    FormularioCambioEstado,
    FormularioConsultaProceso,
    FormularioEntrevista,
    FormularioFiltroCandidatos,
    FormularioPostulacion,
)
from .models import Notificacion, Postulacion


class PostularseView(View):
    """Recibe la postulación pública enviada desde el detalle de la oferta."""

    def post(self, request, slug, *args, **kwargs):
        oferta = get_object_or_404(Vacante.objetos.publicas(), slug=slug)
        formulario = FormularioPostulacion(
            request.POST, request.FILES, vacante=oferta
        )
        if formulario.is_valid():
            postulacion = formulario.save()
            return redirect(
                reverse(
                    "postulaciones:confirmacion",
                    kwargs={"radicado": postulacion.radicado},
                )
            )
        messages.error(
            request, "Revise los datos del formulario para enviar su postulación."
        )
        return render(
            request,
            "portal/oferta.html",
            {"oferta": oferta, "formulario": formulario},
        )


class ConfirmacionView(TemplateView):
    """Muestra el número de radicado al aspirante (RF06, CP07)."""

    template_name = "postulaciones/confirmacion.html"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["postulacion"] = get_object_or_404(
            Postulacion.objetos.select_related("vacante", "vacante__empresa"),
            radicado=kwargs["radicado"],
        )
        return contexto


class CandidatosView(EmpresaMixin, ListView):
    """
    Bandeja de candidatos con filtros, búsqueda y orden (RF08).

    Mide el tiempo de la consulta para evidenciar el RNF01: la bandeja debe
    responder en menos de tres segundos con 1.000 hojas de vida (CP16).
    """

    model = Postulacion
    template_name = "postulaciones/candidatos.html"
    context_object_name = "candidatos"
    campo_empresa = "vacante__empresa"

    def get_paginate_by(self, queryset):
        from django.conf import settings

        return settings.TL_TAMANO_PAGINA

    @property
    def formulario(self):
        if not hasattr(self, "_formulario"):
            self._formulario = FormularioFiltroCandidatos(
                self.request.GET or None,
                vacantes=Vacante.objetos.de_empresa(self.empresa),
            )
        return self._formulario

    def get_queryset(self):
        inicio = time.perf_counter()
        consulta = self.formulario.aplicar(super().get_queryset())
        consulta = consulta.select_related("vacante")
        self.total_resultados = consulta.count()
        self.milisegundos = round((time.perf_counter() - inicio) * 1000, 1)
        return consulta

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update(
            {
                "formulario": self.formulario,
                "total_resultados": self.total_resultados,
                "milisegundos": self.milisegundos,
                "estados": Postulacion.Estado.choices,
            }
        )
        return contexto


class CandidatoView(EmpresaMixin, DetailView):
    """Detalle del candidato con su hoja de vida e historial (RF09, RF10)."""

    model = Postulacion
    template_name = "postulaciones/candidato.html"
    context_object_name = "candidato"
    campo_empresa = "vacante__empresa"

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .select_related("vacante")
            .prefetch_related("historial", "entrevistas", "notificaciones")
        )

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["formulario_estado"] = FormularioCambioEstado(
            initial={"estado": self.object.estado}
        )
        contexto["formulario_entrevista"] = FormularioEntrevista()
        return contexto


class CambiarEstadoView(EmpresaMixin, View):
    """Cambio de etapa del candidato con nota e historial (RF10, CP12)."""

    campo_empresa = "vacante__empresa"

    def post(self, request, pk, *args, **kwargs):
        postulacion = get_object_or_404(
            Postulacion.objetos.de_empresa(self.empresa), pk=pk
        )
        formulario = FormularioCambioEstado(request.POST)
        if formulario.is_valid():
            try:
                postulacion.cambiar_estado(
                    formulario.cleaned_data["estado"],
                    usuario=request.user,
                    nota=formulario.cleaned_data["nota"],
                )
                messages.success(
                    request,
                    f"El candidato pasó a {postulacion.get_estado_display()} "
                    "y se registró la notificación.",
                )
            except ValidationError as error:
                messages.error(request, "; ".join(error.messages))
        else:
            messages.error(request, "No se pudo cambiar el estado.")
        return redirect("postulaciones:candidato", pk=pk)


class AgendarEntrevistaView(EmpresaMixin, View):
    """Agenda la entrevista y notifica al aspirante (RF11, CP12, CP13)."""

    campo_empresa = "vacante__empresa"

    def post(self, request, pk, *args, **kwargs):
        postulacion = get_object_or_404(
            Postulacion.objetos.de_empresa(self.empresa), pk=pk
        )
        formulario = FormularioEntrevista(request.POST)
        if formulario.is_valid():
            entrevista = postulacion.agendar_entrevista(
                fecha_hora=formulario.cleaned_data["fecha_hora"],
                lugar=formulario.cleaned_data["lugar"],
                modalidad=formulario.cleaned_data["modalidad"],
                usuario=request.user,
                nota=formulario.cleaned_data["observaciones"],
            )
            messages.success(
                request,
                "Entrevista agendada para el "
                f"{entrevista.fecha_local:%d/%m/%Y %I:%M %p}.",
            )
        else:
            messages.error(
                request, "Revise la fecha y el lugar de la entrevista."
            )
        return redirect("postulaciones:candidato", pk=pk)


class NotificacionesView(EmpresaMixin, ListView):
    """Registro de los correos generados por la plataforma (RF12)."""

    model = Notificacion
    template_name = "postulaciones/notificaciones.html"
    context_object_name = "notificaciones"
    paginate_by = 25
    campo_empresa = "postulacion__vacante__empresa"

    def get_queryset(self):
        return super().get_queryset().select_related("postulacion").recientes()


class ConsultarProcesoView(FormView):
    """Consulta pública del estado del proceso (RF13, CP13)."""

    form_class = FormularioConsultaProceso
    template_name = "postulaciones/consultar.html"

    def form_valid(self, form):
        postulacion = form.buscar()
        if postulacion is None:
            form.add_error(
                None,
                "No encontramos una postulación con ese radicado y documento.",
            )
            return self.form_invalid(form)
        contexto = self.get_context_data(form=form)
        contexto["postulacion"] = postulacion
        contexto["entrevista"] = postulacion.entrevista_vigente
        return self.render_to_response(contexto)
