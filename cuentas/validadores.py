"""Validadores de contraseña propios de TalentoLink (RF01, CP02)."""

from django.core.exceptions import ValidationError


class ValidadorLetrasYNumeros:
    """
    Exige que la contraseña combine letras y números.

    Django admite validadores como clases con los métodos ``validate`` y
    ``get_help_text``; al implementarlos se integra en la misma cadena de
    validación que los validadores propios del framework (polimorfismo).
    """

    mensaje = "La contraseña debe combinar letras y números."

    def validate(self, password, user=None):
        tiene_letra = any(caracter.isalpha() for caracter in password)
        tiene_numero = any(caracter.isdigit() for caracter in password)
        if not (tiene_letra and tiene_numero):
            raise ValidationError(self.mensaje, code="password_sin_letras_numeros")

    def get_help_text(self):
        return self.mensaje
