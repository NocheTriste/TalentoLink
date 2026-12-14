"""Formularios de vacantes (RF04)."""

from cuentas.forms import FormularioModeloBase
from django import forms

from .models import Vacante


class FormularioVacante(FormularioModeloBase):
    """
    Alta y edición de una vacante.

    La validación del rango salarial vive en ``Vacante.clean()``; el
    ``ModelForm`` la ejecuta al llamar ``full_clean()`` y muestra el error
    sobre el campo correspondiente (CP04), sin duplicar la regla.
    """

    class Meta:
        model = Vacante
        fields = [
            "titulo", "descripcion", "requisitos", "ciudad", "modalidad",
            "tipo_contrato", "experiencia_minima", "nivel_estudios",
            "salario_minimo", "salario_maximo", "cupos",
        ]
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 5}),
            "requisitos": forms.Textarea(attrs={"rows": 4}),
            "salario_minimo": forms.NumberInput(attrs={"step": 50000}),
            "salario_maximo": forms.NumberInput(attrs={"step": 50000}),
        }
