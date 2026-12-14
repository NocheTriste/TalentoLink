"""Registro de los modelos del proceso en el sitio de administración."""

from django.contrib import admin

from .models import Entrevista, HistorialEstado, Notificacion, Postulacion


class HistorialInline(admin.TabularInline):
    model = HistorialEstado
    extra = 0
    readonly_fields = ("estado_anterior", "estado_nuevo", "usuario", "creado_en")


@admin.register(Postulacion)
class PostulacionAdmin(admin.ModelAdmin):
    list_display = (
        "radicado", "nombre_completo", "vacante", "estado",
        "anios_experiencia", "autoriza_datos", "creado_en",
    )
    list_filter = ("estado", "nivel_estudios", "autoriza_datos")
    search_fields = ("radicado", "nombres", "apellidos", "documento")
    readonly_fields = ("radicado", "fecha_autorizacion", "politica_version")
    inlines = [HistorialInline]


@admin.register(Entrevista)
class EntrevistaAdmin(admin.ModelAdmin):
    list_display = ("postulacion", "fecha_hora", "lugar", "modalidad")
    list_filter = ("modalidad",)


@admin.register(Notificacion)
class NotificacionAdmin(admin.ModelAdmin):
    list_display = ("creado_en", "tipo", "destinatario", "asunto", "enviado")
    list_filter = ("tipo", "enviado")
    search_fields = ("destinatario", "asunto")
