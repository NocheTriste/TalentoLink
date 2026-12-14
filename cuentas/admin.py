"""Registro de los modelos de cuentas en el sitio de administración."""

from django.contrib import admin

from .models import Empresa, Usuario


@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "nit", "ciudad", "sector", "activa", "creado_en")
    search_fields = ("nombre", "nit")
    list_filter = ("sector", "activa")


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ("correo", "nombre_completo", "empresa", "rol", "activo")
    search_fields = ("correo", "nombres", "apellidos")
    list_filter = ("rol", "activo")
    readonly_fields = ("intentos_fallidos", "bloqueado_hasta", "last_login")
