"""Rutas públicas del portal de empleo."""

from django.urls import path

from . import views_portal

app_name = "portal"

urlpatterns = [
    path("", views_portal.InicioView.as_view(), name="inicio"),
    path("ofertas/", views_portal.OfertasView.as_view(), name="ofertas"),
    path("ofertas/<slug:slug>/", views_portal.OfertaView.as_view(), name="oferta"),
]
