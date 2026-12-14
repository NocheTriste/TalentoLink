"""
Formularios de registro, ingreso y gestión de usuarios.

Los formularios son la capa donde se valida la entrada del usuario antes de
llegar al modelo. Al heredar de ``ModelForm`` se reutilizan las reglas ya
declaradas en los modelos y solo se agrega lo propio de cada pantalla.
"""

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Empresa, Usuario


class FormularioBase(forms.Form):
    """Añade las clases CSS de la interfaz a todos los campos (DRY)."""

    css_control = "control"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._decorar_campos()

    def _decorar_campos(self):
        for campo in self.fields.values():
            clases = campo.widget.attrs.get("class", "")
            campo.widget.attrs["class"] = f"{clases} {self.css_control}".strip()


class FormularioModeloBase(forms.ModelForm):
    """Misma decoración de campos para los formularios de modelo."""

    css_control = "control"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            clases = campo.widget.attrs.get("class", "")
            campo.widget.attrs["class"] = f"{clases} {self.css_control}".strip()


class FormularioRegistroEmpresa(FormularioModeloBase):
    """
    Registra la empresa y su usuario administrador en una sola operación
    (RF01, CP01). La contraseña pasa por los validadores del proyecto (CP02).
    """

    nombres = forms.CharField(label="Nombres del administrador", max_length=80)
    apellidos = forms.CharField(label="Apellidos del administrador", max_length=80)
    correo = forms.EmailField(label="Correo del administrador")
    password1 = forms.CharField(
        label="Contraseña", widget=forms.PasswordInput, min_length=8
    )
    password2 = forms.CharField(
        label="Confirmar contraseña", widget=forms.PasswordInput
    )

    class Meta:
        model = Empresa
        fields = [
            "nombre", "nit", "sector", "ciudad",
            "direccion", "telefono", "correo_contacto",
        ]
        labels = {"nombre": "Razón social"}

    def clean_correo(self):
        correo = self.cleaned_data["correo"].strip().lower()
        if Usuario.objetos.filter(correo=correo).exists():
            raise ValidationError("Ya existe un usuario registrado con este correo.")
        return correo

    def clean(self):
        datos = super().clean()
        password1, password2 = datos.get("password1"), datos.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "Las dos contraseñas no coinciden.")
        if password1:
            try:
                validate_password(password1)
            except ValidationError as error:
                self.add_error("password1", error)
        return datos

    @transaction.atomic
    def save(self, commit=True):
        """Guarda la empresa y crea su administrador dentro de una transacción."""
        empresa = super().save(commit=True)
        self.usuario = Usuario.objetos.create_user(
            correo=self.cleaned_data["correo"],
            password=self.cleaned_data["password1"],
            nombres=self.cleaned_data["nombres"],
            apellidos=self.cleaned_data["apellidos"],
            empresa=empresa,
            rol=Usuario.Rol.ADMINISTRADOR,
        )
        return empresa


class FormularioIngreso(FormularioBase):
    """Inicio de sesión con correo y contraseña (RF02, CP09, CP10)."""

    correo = forms.EmailField(label="Correo electrónico")
    password = forms.CharField(label="Contraseña", widget=forms.PasswordInput)

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.usuario = None
        super().__init__(*args, **kwargs)

    def clean(self):
        datos = super().clean()
        correo, password = datos.get("correo"), datos.get("password")
        if correo and password:
            usuario = Usuario.objetos.filter(correo=correo.lower()).first()
            if usuario and usuario.esta_bloqueado:
                raise ValidationError(
                    "La cuenta está bloqueada temporalmente por intentos "
                    "fallidos. Intente de nuevo en unos minutos."
                )
            self.usuario = authenticate(
                self.request, username=correo, password=password
            )
            if self.usuario is None:
                raise ValidationError("El correo o la contraseña no son correctos.")
        return datos

    def obtener_usuario(self):
        return self.usuario


class FormularioUsuario(FormularioModeloBase):
    """Alta de reclutadores por parte del administrador (RF03)."""

    password1 = forms.CharField(
        label="Contraseña", widget=forms.PasswordInput, min_length=8
    )

    class Meta:
        model = Usuario
        fields = ["nombres", "apellidos", "correo", "rol"]

    def clean_correo(self):
        correo = self.cleaned_data["correo"].strip().lower()
        if Usuario.objetos.filter(correo=correo).exists():
            raise ValidationError("Ya existe un usuario con este correo.")
        return correo

    def clean_password1(self):
        password = self.cleaned_data["password1"]
        validate_password(password)
        return password

    def save(self, commit=True):
        return Usuario.objetos.create_user(
            correo=self.cleaned_data["correo"],
            password=self.cleaned_data["password1"],
            nombres=self.cleaned_data["nombres"],
            apellidos=self.cleaned_data["apellidos"],
            rol=self.cleaned_data["rol"],
            empresa=self.empresa,
        )


class FormularioEmpresa(FormularioModeloBase):
    """Edición de los datos de la empresa."""

    class Meta:
        model = Empresa
        fields = [
            "nombre", "nit", "sector", "ciudad",
            "direccion", "telefono", "correo_contacto",
        ]
