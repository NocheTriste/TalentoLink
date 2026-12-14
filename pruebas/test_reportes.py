"""
Casos de prueba de reportes, exportación y recorrido general.

CP17, CP19 y CP20 de la Tabla de verificación.
"""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from postulaciones.models import Postulacion
from reportes.servicios import ReporteProceso
from vacantes.models import Vacante

from .base import CasoBase


class PruebasReportes(CasoBase):
    """CP17: cálculo de los indicadores del proceso."""

    def setUp(self):
        super().setUp()
        self.ingresar_como(self.administrador)
        self.primera = self.crear_postulacion(documento="1111")
        self.segunda = self.crear_postulacion(documento="2222", nombres="Carlos")
        self.tercera = self.crear_postulacion(
            documento="3333", vacante=self.vacante_pausada
        )

    def test_cp17_postulaciones_por_vacante_y_tiempos_promedio(self):
        """CP17: el reporte agrupa por vacante y promedia los tiempos."""
        # Primera respuesta: dos días después de recibir la hoja de vida
        self.primera.creado_en = timezone.now() - timedelta(days=4)
        self.primera.save(update_fields=["creado_en"])
        self.primera.cambiar_estado(
            Postulacion.Estado.EN_REVISION, usuario=self.administrador
        )
        Postulacion.objetos.filter(pk=self.primera.pk).update(
            fecha_primer_contacto=self.primera.creado_en + timedelta(days=2)
        )

        # Vacante cerrada diez días después de su publicación
        Vacante.objetos.filter(pk=self.vacante.pk).update(
            estado=Vacante.Estado.CERRADA,
            fecha_publicacion=timezone.now() - timedelta(days=12),
            fecha_cierre=timezone.now() - timedelta(days=2),
        )

        reporte = ReporteProceso(self.empresa)
        por_vacante = {fila.titulo: fila.total for fila in reporte.postulaciones_por_vacante()}
        self.assertEqual(por_vacante["Auxiliar contable"], 2)
        self.assertEqual(por_vacante["Auxiliar de bodega"], 1)
        self.assertEqual(reporte.tiempo_promedio_primera_respuesta(), 2.0)
        self.assertEqual(reporte.tiempo_promedio_cierre(), 10.0)
        self.assertEqual(reporte.tasa_autorizacion_datos(), 100.0)

    def test_la_distribucion_por_estado_suma_el_total(self):
        reporte = ReporteProceso(self.empresa)
        distribucion = reporte.distribucion_por_estado()
        self.assertEqual(sum(fila["total"] for fila in distribucion), 3)
        self.assertEqual(len(distribucion), len(Postulacion.Estado.choices))

    def test_la_pantalla_de_reportes_muestra_los_indicadores(self):
        respuesta = self.client.get(reverse("reportes:reportes"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["total_postulaciones"], 3)
        self.assertContains(respuesta, "Postulaciones por vacante")

    def test_cp20_exportacion_a_csv(self):
        """CP20: el CSV incluye el encabezado y una fila por postulación."""
        respuesta = self.client.get(reverse("reportes:exportar_csv"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta["Content-Type"], "text/csv")
        self.assertIn("attachment", respuesta["Content-Disposition"])

        contenido = b"".join(respuesta.streaming_content).decode("utf-8")
        lineas = [linea for linea in contenido.splitlines() if linea.strip()]
        self.assertIn("Radicado", lineas[0])
        self.assertEqual(len(lineas), 4)  # encabezado + tres postulaciones
        self.assertIn(self.primera.radicado, contenido)

    def test_el_reporte_de_una_empresa_no_incluye_datos_de_otra(self):
        from cuentas.models import Empresa

        otra = Empresa.objetos.create(
            nombre="Otra Pyme S.A.S.",
            nit="900.999.111-3",
            ciudad="Pereira",
            correo_contacto="otra@pyme.co",
        )
        self.assertEqual(ReporteProceso(otra).postulaciones.count(), 0)


class PruebasRecorrido(CasoBase):
    """CP19: recorrido completo sin errores del servidor."""

    def test_cp19_las_pantallas_publicas_responden_correctamente(self):
        rutas = [
            reverse("portal:inicio"),
            reverse("portal:ofertas"),
            reverse("postulaciones:consultar"),
            reverse("cuentas:ingresar"),
            reverse("cuentas:registrar"),
            self.vacante.get_absolute_url(),
        ]
        for ruta in rutas:
            with self.subTest(ruta=ruta):
                self.assertEqual(self.client.get(ruta).status_code, 200)

    def test_cp19_las_pantallas_privadas_responden_correctamente(self):
        postulacion = self.crear_postulacion()
        self.ingresar_como(self.administrador)
        rutas = [
            reverse("cuentas:panel"),
            reverse("cuentas:usuarios"),
            reverse("cuentas:crear_usuario"),
            reverse("cuentas:empresa"),
            reverse("vacantes:lista"),
            reverse("vacantes:crear"),
            reverse("vacantes:editar", args=[self.vacante.pk]),
            reverse("postulaciones:candidatos"),
            reverse("postulaciones:candidato", args=[postulacion.pk]),
            reverse("postulaciones:notificaciones"),
            reverse("reportes:reportes"),
        ]
        for ruta in rutas:
            with self.subTest(ruta=ruta):
                self.assertEqual(self.client.get(ruta).status_code, 200)

    def test_las_pantallas_privadas_exigen_sesion(self):
        respuesta = self.client.get(reverse("postulaciones:candidatos"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("cuentas:ingresar"), respuesta["Location"])

    def test_el_recorrido_del_aspirante_de_principio_a_fin(self):
        """Postularse, ser movido a entrevista y consultar el radicado."""
        self.client.post(
            reverse("postulaciones:postularse", args=[self.vacante.slug]),
            self.datos_postulacion(),
        )
        postulacion = Postulacion.objetos.get(documento="1020304050")

        self.ingresar_como(self.administrador)
        self.client.post(
            reverse("postulaciones:agendar_entrevista", args=[postulacion.pk]),
            {
                "fecha_hora": self.manana().strftime("%Y-%m-%dT%H:%M"),
                "lugar": "Oficina principal",
                "modalidad": "PRESENCIAL",
            },
        )
        self.client.logout()
        respuesta = self.client.post(
            reverse("postulaciones:consultar"),
            {"radicado": postulacion.radicado, "documento": postulacion.documento},
        )
        self.assertEqual(
            respuesta.context["postulacion"].estado, Postulacion.Estado.ENTREVISTA
        )
