"""Vistas privadas de gestión de vacantes (RF04)."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView, View

from nucleo.mixins import EmpresaMixin, SoloAdministradorMixin

from .forms import FormularioVacante
from .models import Vacante


class VacantesView(EmpresaMixin, ListView):
    """Listado de las vacantes de la empresa con su número de postulaciones."""

    model = Vacante
    template_name = "vacantes/lista.html"
    context_object_name = "vacantes"
    paginate_by = 10

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .con_conteo_postulaciones()
            .order_by("-fecha_publicacion", "-creado_en")
        )


class CrearVacanteView(SoloAdministradorMixin, EmpresaMixin, CreateView):
    """Publicación de una vacante nueva (CP03, CP04, CP15)."""

    model = Vacante
    form_class = FormularioVacante
    template_name = "vacantes/formulario.html"
    success_url = reverse_lazy("vacantes:lista")

    def form_valid(self, form):
        form.instance.empresa = self.empresa
        form.instance.creada_por = self.request.user
        form.instance.estado = Vacante.Estado.ABIERTA
        messages.success(
            self.request, f"La vacante «{form.instance.titulo}» quedó publicada."
        )
        return super().form_valid(form)


class EditarVacanteView(SoloAdministradorMixin, EmpresaMixin, UpdateView):
    """Edición de una vacante existente (RF04)."""

    model = Vacante
    form_class = FormularioVacante
    template_name = "vacantes/formulario.html"
    success_url = reverse_lazy("vacantes:lista")

    def form_valid(self, form):
        messages.success(self.request, "La vacante se actualizó correctamente.")
        return super().form_valid(form)


class AccionVacanteView(SoloAdministradorMixin, EmpresaMixin, View):
    """
    Ejecuta una transición de estado sobre la vacante.

    Delega la regla en el método ``aplicar_accion`` del modelo: la vista
    solo traduce la acción recibida y el mensaje de respuesta (CP14).
    """

    def post(self, request, pk, accion, *args, **kwargs):
        vacante = get_object_or_404(Vacante, pk=pk, empresa=self.empresa)
        try:
            mensaje = vacante.aplicar_accion(accion)
            messages.success(request, mensaje)
        except ValidationError as error:
            messages.error(request, "; ".join(error.messages))
        return redirect("vacantes:lista")
