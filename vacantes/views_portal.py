"""
Vistas públicas del portal de empleo (RF05).

No requieren sesión: cualquier persona puede ver las ofertas abiertas,
abrir el detalle de una vacante por su enlace propio y postularse.
"""

from django.views.generic import DetailView, ListView, TemplateView

from postulaciones.forms import FormularioPostulacion

from .models import Vacante


class InicioView(TemplateView):
    """Página de inicio del portal público."""

    template_name = "portal/inicio.html"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["ofertas_recientes"] = (
            Vacante.objetos.publicas().select_related("empresa")[:6]
        )
        contexto["total_ofertas"] = Vacante.objetos.publicas().count()
        return contexto


class OfertasView(ListView):
    """Portal de ofertas con búsqueda (RF05, CP03, CP14)."""

    template_name = "portal/ofertas.html"
    context_object_name = "ofertas"
    paginate_by = 10

    def get_queryset(self):
        texto = self.request.GET.get("q", "").strip()
        ciudad = self.request.GET.get("ciudad", "").strip()
        consulta = Vacante.objetos.publicas().select_related("empresa")
        if ciudad:
            consulta = consulta.filter(ciudad__icontains=ciudad)
        return consulta.buscar(texto)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["q"] = self.request.GET.get("q", "")
        contexto["ciudad"] = self.request.GET.get("ciudad", "")
        return contexto


class OfertaView(DetailView):
    """
    Detalle de la oferta con el formulario de postulación (RF05, RF06).

    Solo se resuelven las vacantes abiertas: una vacante pausada o cerrada
    devuelve 404 y deja de ser visible en el portal (CP14).
    """

    template_name = "portal/oferta.html"
    context_object_name = "oferta"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return Vacante.objetos.publicas().select_related("empresa")

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.setdefault(
            "formulario", FormularioPostulacion(vacante=self.object)
        )
        return contexto
