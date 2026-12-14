"""
Backend de autenticación por correo electrónico.

Extiende ``ModelBackend`` para añadir el bloqueo temporal del RNF02 sin
reescribir la verificación de la contraseña, que sigue a cargo de Django.
"""

from django.contrib.auth.backends import ModelBackend

from .models import Usuario


class BackendCorreo(ModelBackend):
    """Autentica con el correo y controla los intentos fallidos (CP09, CP10)."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        correo = (username or kwargs.get("correo") or "").strip().lower()
        if not correo or password is None:
            return None
        try:
            usuario = Usuario.objetos.get(correo=correo)
        except Usuario.DoesNotExist:
            return None

        if usuario.esta_bloqueado:
            return None

        if usuario.check_password(password) and self.user_can_authenticate(usuario):
            usuario.reiniciar_intentos()
            return usuario

        usuario.registrar_intento_fallido()
        return None

    def user_can_authenticate(self, user) -> bool:
        return bool(user.activo) and not user.esta_bloqueado
