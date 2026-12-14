"""Rutas del proceso de selección."""

from django.urls import path

from . import views

app_name = "postulaciones"

urlpatterns = [
    path(
        "oferta/<slug:slug>/postularse/",
        views.PostularseView.as_view(),
        name="postularse",
    ),
    path(
        "confirmacion/<str:radicado>/",
        views.ConfirmacionView.as_view(),
        name="confirmacion",
    ),
    path("candidatos/", views.CandidatosView.as_view(), name="candidatos"),
    path("candidatos/<int:pk>/", views.CandidatoView.as_view(), name="candidato"),
    path(
        "candidatos/<int:pk>/estado/",
        views.CambiarEstadoView.as_view(),
        name="cambiar_estado",
    ),
    path(
        "candidatos/<int:pk>/entrevista/",
        views.AgendarEntrevistaView.as_view(),
        name="agendar_entrevista",
    ),
    path("notificaciones/", views.NotificacionesView.as_view(), name="notificaciones"),
    path("consultar/", views.ConsultarProcesoView.as_view(), name="consultar"),
]
