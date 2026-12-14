"""Registro de vacantes en el sitio de administración."""

from django.contrib import admin

from .models import Vacante


@admin.register(Vacante)
class VacanteAdmin(admin.ModelAdmin):
    list_display = ("titulo", "empresa", "ciudad", "estado", "fecha_publicacion")
    list_filter = ("estado", "modalidad", "ciudad")
    search_fields = ("titulo", "ciudad", "descripcion")
    prepopulated_fields = {"slug": ("titulo",)}
