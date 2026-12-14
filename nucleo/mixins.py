"""
Mixins de control de acceso reutilizados por las vistas basadas en clases.

Son clases pequeñas que se combinan por *herencia múltiple* con las vistas
genéricas de Django. Encapsulan en un solo lugar la regla de negocio
«cada usuario solo ve la información de su empresa» (RNF02, CP15).
"""

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied


class EmpresaMixin(LoginRequiredMixin):
    """Restringe cualquier consulta a los registros de la empresa del usuario."""

    campo_empresa = "empresa"

    @property
    def empresa(self):
        """Empresa a la que pertenece el usuario autenticado."""
        return self.request.user.empresa

    def get_queryset(self):
        consulta = super().get_queryset()
        return consulta.filter(**{self.campo_empresa: self.empresa})

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["empresa"] = self.empresa
        return contexto


class RolRequeridoMixin(UserPassesTestMixin):
    """
    Permite el acceso solo a los roles indicados en ``roles_permitidos``.

    Implementa el método ``test_func`` que declara ``UserPassesTestMixin``:
    cada vista define sus roles y el mixin aplica la misma verificación.
    """

    roles_permitidos: tuple = ()

    def test_func(self) -> bool:
        usuario = self.request.user
        if not usuario.is_authenticated:
            return False
        return usuario.rol in self.roles_permitidos

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied(
                "Su rol no tiene permiso para acceder a esta opción."
            )
        return super().handle_no_permission()


class SoloAdministradorMixin(RolRequeridoMixin):
    """Atajo para las vistas que solo puede usar el administrador (CP15)."""

    @property
    def roles_permitidos(self):
        from cuentas.models import Usuario

        return (Usuario.Rol.ADMINISTRADOR,)
