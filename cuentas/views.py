"""
Vistas de cuentas: registro, ingreso, panel y gestión de usuarios.

Todas son vistas basadas en clases. Cada pantalla hereda de la vista
genérica que resuelve su caso de uso (``CreateView``, ``ListView``,
``UpdateView``) y le suma los mixins de seguridad del paquete ``nucleo``.
"""

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, FormView, ListView, TemplateView, UpdateView, View

from nucleo.mixins import EmpresaMixin, SoloAdministradorMixin
from postulaciones.models import Postulacion
from reportes.servicios import ReporteProceso
from vacantes.models import Vacante

from .forms import (
    FormularioEmpresa,
    FormularioIngreso,
    FormularioRegistroEmpresa,
    FormularioUsuario,
)
from .models import Usuario


class RegistrarEmpresaView(CreateView):
    """RF01: registra la empresa y deja la sesión iniciada (CP01)."""

    form_class = FormularioRegistroEmpresa
    template_name = "cuentas/registro.html"
    success_url = reverse_lazy("cuentas:panel")

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        login(self.request, form.usuario, backend="cuentas.backends.BackendCorreo")
        messages.success(
            self.request,
            f"Empresa {form.instance.nombre} registrada. Ya puede publicar vacantes.",
        )
        return respuesta


class IngresarView(FormView):
    """RF02: inicio de sesión con el backend de correo."""

    form_class = FormularioIngreso
    template_name = "cuentas/ingresar.html"
    success_url = reverse_lazy("cuentas:panel")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def form_valid(self, form):
        login(
            self.request,
            form.obtener_usuario(),
            backend="cuentas.backends.BackendCorreo",
        )
        return super().form_valid(form)


class SalirView(View):
    """RF02: cierre de sesión."""

    def get(self, request, *args, **kwargs):
        return self.post(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        logout(request)
        messages.info(request, "Su sesión se cerró correctamente.")
        return redirect("portal:inicio")


class PanelView(LoginRequiredMixin, TemplateView):
    """Tablero de la empresa con los indicadores del proceso."""

    template_name = "cuentas/panel.html"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        empresa = self.request.user.empresa
        reporte = ReporteProceso(empresa)
        contexto.update(
            {
                "empresa": empresa,
                "vacantes_abiertas": Vacante.objetos.de_empresa(empresa).publicas().count(),
                "total_vacantes": Vacante.objetos.de_empresa(empresa).count(),
                "total_postulaciones": Postulacion.objetos.de_empresa(empresa).count(),
                "sin_revisar": Postulacion.objetos.de_empresa(empresa)
                .filter(estado=Postulacion.Estado.RECIBIDO)
                .count(),
                "distribucion": reporte.distribucion_por_estado(),
                "ultimas": Postulacion.objetos.de_empresa(empresa).recientes()[:5],
                "promedio_respuesta": reporte.tiempo_promedio_primera_respuesta(),
            }
        )
        return contexto


class UsuariosView(SoloAdministradorMixin, EmpresaMixin, ListView):
    """RF03: lista de usuarios de la empresa (CP15)."""

    model = Usuario
    template_name = "cuentas/usuarios.html"
    context_object_name = "usuarios"


class CrearUsuarioView(SoloAdministradorMixin, LoginRequiredMixin, CreateView):
    """RF03: alta de un reclutador."""

    form_class = FormularioUsuario
    template_name = "cuentas/usuario_formulario.html"
    success_url = reverse_lazy("cuentas:usuarios")

    def get_form(self, form_class=None):
        formulario = super().get_form(form_class)
        formulario.empresa = self.request.user.empresa
        return formulario

    def form_valid(self, form):
        usuario = form.save()
        messages.success(self.request, f"Usuario {usuario.nombre_completo} creado.")
        return redirect(self.success_url)


class CambiarEstadoUsuarioView(SoloAdministradorMixin, EmpresaMixin, View):
    """RF03: quita o restablece el acceso de un usuario."""

    def post(self, request, pk, *args, **kwargs):
        usuario = Usuario.objetos.get(pk=pk, empresa=request.user.empresa)
        if usuario == request.user:
            messages.error(request, "No puede desactivar su propio usuario.")
        else:
            usuario.activo = not usuario.activo
            usuario.save(update_fields=["activo"])
            estado = "activado" if usuario.activo else "desactivado"
            messages.success(request, f"Usuario {estado} correctamente.")
        return redirect("cuentas:usuarios")


class EmpresaView(SoloAdministradorMixin, LoginRequiredMixin, UpdateView):
    """Datos de la empresa y herramientas del prototipo."""

    form_class = FormularioEmpresa
    template_name = "cuentas/empresa.html"
    success_url = reverse_lazy("cuentas:empresa")

    def get_object(self, queryset=None):
        return self.request.user.empresa

    def form_valid(self, form):
        messages.success(self.request, "Datos de la empresa actualizados.")
        return super().form_valid(form)
