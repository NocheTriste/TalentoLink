"""Rutas privadas de vacantes."""

from django.urls import path

from . import views

app_name = "vacantes"

urlpatterns = [
    path("", views.VacantesView.as_view(), name="lista"),
    path("nueva/", views.CrearVacanteView.as_view(), name="crear"),
    path("<int:pk>/editar/", views.EditarVacanteView.as_view(), name="editar"),
    path(
        "<int:pk>/accion/<str:accion>/",
        views.AccionVacanteView.as_view(),
        name="accion",
    ),
]
