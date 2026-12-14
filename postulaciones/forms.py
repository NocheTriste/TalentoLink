"""Formularios del proceso de selección."""

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from cuentas.forms import FormularioBase, FormularioModeloBase
from nucleo.opciones import NivelEstudios

from .models import Entrevista, Postulacion


class FormularioPostulacion(FormularioModeloBase):
    """
    Formulario público de postulación (RF06, RF07).

    Valida el PDF con el validador del modelo, exige la autorización de
    datos (CP05) y bloquea las postulaciones duplicadas (CP08).
    """

    autoriza_datos = forms.BooleanField(
        label=(
            "Autorizo de manera previa, expresa e informada el tratamiento de "
            "mis datos personales conforme a la Ley 1581 de 2012 y al aviso de "
            "privacidad de la empresa."
        ),
        required=True,
        error_messages={
            "required": "Debe autorizar el tratamiento de sus datos personales "
            "para completar la postulación."
        },
    )

    class Meta:
        model = Postulacion
        fields = [
            "nombres", "apellidos", "tipo_documento", "documento",
            "correo", "telefono", "ciudad", "anios_experiencia",
            "nivel_estudios", "aspiracion_salarial", "hoja_de_vida",
            "autoriza_datos",
        ]
        widgets = {
            "aspiracion_salarial": forms.NumberInput(attrs={"step": 50000}),
        }

    def __init__(self, *args, vacante=None, **kwargs):
        self.vacante = vacante
        super().__init__(*args, **kwargs)
        self.fields["hoja_de_vida"].widget.attrs["accept"] = "application/pdf"

    def clean_documento(self):
        documento = self.cleaned_data["documento"].strip()
        duplicada = Postulacion.objetos.filter(
            vacante=self.vacante, documento=documento
        ).exists()
        if duplicada:
            raise ValidationError(
                "Ya existe una postulación con este número de documento para "
                "esta vacante."
            )
        return documento

    def save(self, commit=True):
        postulacion = super().save(commit=False)
        postulacion.vacante = self.vacante
        if commit:
            postulacion.save()
            postulacion.registrar_llegada()
        return postulacion


class FormularioFiltroCandidatos(FormularioBase):
    """Filtros de la bandeja de candidatos (RF08, CP11)."""

    texto = forms.CharField(label="Buscar", required=False)
    estado = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[("", "Todos")] + list(Postulacion.Estado.choices),
    )
    experiencia_minima = forms.IntegerField(
        label="Experiencia mínima (años)", required=False, min_value=0
    )
    nivel_estudios = forms.ChoiceField(
        label="Nivel de estudios",
        required=False,
        choices=[("", "Cualquiera")] + list(NivelEstudios.choices),
    )
    ciudad = forms.CharField(label="Ciudad", required=False)
    aspiracion_maxima = forms.IntegerField(
        label="Aspiración salarial hasta", required=False, min_value=0
    )
    vacante = forms.ChoiceField(label="Vacante", required=False, choices=[])
    orden = forms.ChoiceField(
        label="Ordenar por",
        required=False,
        choices=[
            ("-creado_en", "Más recientes"),
            ("creado_en", "Más antiguas"),
            ("-anios_experiencia", "Mayor experiencia"),
            ("apellidos", "Apellido A-Z"),
        ],
    )

    def __init__(self, *args, vacantes=None, **kwargs):
        super().__init__(*args, **kwargs)
        opciones = [("", "Todas")]
        for vacante in vacantes or []:
            opciones.append((str(vacante.pk), vacante.titulo))
        self.fields["vacante"].choices = opciones

    def aplicar(self, consulta):
        """Aplica los filtros válidos sobre la consulta de la bandeja."""
        if not self.is_valid():
            return consulta.recientes()
        datos = self.cleaned_data
        resultado = consulta.aplicar_filtros(**datos)
        if datos.get("vacante"):
            resultado = resultado.filter(vacante_id=datos["vacante"])
        return resultado.order_by(datos.get("orden") or "-creado_en")


class FormularioCambioEstado(FormularioBase):
    """Cambio de etapa con nota para el historial (RF10)."""

    estado = forms.ChoiceField(label="Nuevo estado", choices=Postulacion.Estado.choices)
    nota = forms.CharField(
        label="Nota interna",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class FormularioEntrevista(FormularioModeloBase):
    """Agendamiento de la entrevista (RF11)."""

    class Meta:
        model = Entrevista
        fields = ["fecha_hora", "lugar", "modalidad", "observaciones"]
        widgets = {
            "fecha_hora": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
            "observaciones": forms.Textarea(attrs={"rows": 3}),
        }
        labels = {"fecha_hora": "Fecha y hora (hora de Colombia)"}

    def clean_fecha_hora(self):
        """La fecha se interpreta en la hora local de Colombia (CP13)."""
        fecha_hora = self.cleaned_data["fecha_hora"]
        if timezone.is_naive(fecha_hora):
            fecha_hora = timezone.make_aware(
                fecha_hora, timezone.get_current_timezone()
            )
        if fecha_hora < timezone.now():
            raise ValidationError("La entrevista no puede agendarse en el pasado.")
        return fecha_hora


class FormularioConsultaProceso(FormularioBase):
    """Consulta del estado por parte del aspirante (RF13, CP13)."""

    radicado = forms.CharField(label="Número de radicado", max_length=25)
    documento = forms.CharField(label="Número de documento", max_length=20)

    def buscar(self):
        """Devuelve la postulación si el radicado y el documento coinciden."""
        if not self.is_valid():
            return None
        return (
            Postulacion.objetos.filter(
                radicado__iexact=self.cleaned_data["radicado"].strip(),
                documento=self.cleaned_data["documento"].strip(),
            )
            .select_related("vacante", "vacante__empresa")
            .first()
        )
