"""Rutas de reportes."""

from django.urls import path

from . import views

app_name = "reportes"

urlpatterns = [
    path("", views.ReportesView.as_view(), name="reportes"),
    path("csv/", views.ExportarCSVView.as_view(), name="exportar_csv"),
]
