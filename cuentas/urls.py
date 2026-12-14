"""Rutas de la aplicación de cuentas."""

from django.urls import path

from . import views

app_name = "cuentas"

urlpatterns = [
    path("registrar/", views.RegistrarEmpresaView.as_view(), name="registrar"),
    path("ingresar/", views.IngresarView.as_view(), name="ingresar"),
    path("salir/", views.SalirView.as_view(), name="salir"),
    path("panel/", views.PanelView.as_view(), name="panel"),
    path("usuarios/", views.UsuariosView.as_view(), name="usuarios"),
    path("usuarios/nuevo/", views.CrearUsuarioView.as_view(), name="crear_usuario"),
    path(
        "usuarios/<int:pk>/estado/",
        views.CambiarEstadoUsuarioView.as_view(),
        name="cambiar_estado_usuario",
    ),
    path("empresa/", views.EmpresaView.as_view(), name="empresa"),
]
