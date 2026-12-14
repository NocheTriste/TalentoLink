"""
Casos de prueba del proceso de selección.

CP05, CP06, CP07, CP08, CP11, CP12, CP13, CP16, CP18 y CP22 de la Tabla
de verificación.
"""

import time

from django.core import mail
from django.db import connection
from django.urls import reverse

from nucleo.opciones import NivelEstudios
from postulaciones.models import HistorialEstado, Notificacion, Postulacion

from .base import CasoBase, archivo_no_pdf, archivo_pdf, archivo_pdf_falso


class PruebasPostulacion(CasoBase):
    """CP05 a CP08: validaciones del formulario público de postulación."""

    @property
    def url(self):
        return reverse("postulaciones:postularse", args=[self.vacante.slug])

    def test_cp07_postulacion_valida_genera_radicado(self):
        """CP07: la postulación correcta queda radicada y notificada."""
        respuesta = self.client.post(
            self.url, self.datos_postulacion(), follow=True
        )
        self.assertEqual(respuesta.status_code, 200)
        postulacion = Postulacion.objetos.get(documento="1020304050")
        self.assertTrue(postulacion.radicado.startswith("TL-"))
        self.assertContains(respuesta, postulacion.radicado)
        self.assertEqual(postulacion.estado, Postulacion.Estado.RECIBIDO)
        self.assertTrue(postulacion.hoja_de_vida.name.endswith(".pdf"))
        # Se registran los dos correos: al aspirante y a la empresa (RF12)
        self.assertEqual(postulacion.notificaciones.count(), 2)
        self.assertEqual(len(mail.outbox), 2)

    def test_cp05_postulacion_sin_autorizacion_es_rechazada(self):
        """CP05: sin autorización de datos la postulación no se guarda."""
        datos = self.datos_postulacion()
        datos.pop("autoriza_datos")
        respuesta = self.client.post(self.url, datos)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("autoriza_datos", respuesta.context["formulario"].errors)
        self.assertFalse(Postulacion.objetos.exists())

    def test_la_autorizacion_queda_registrada_con_fecha_y_version(self):
        """RF07 y RNF04: se guarda la fecha y la versión de la política."""
        self.client.post(self.url, self.datos_postulacion())
        postulacion = Postulacion.objetos.get(documento="1020304050")
        self.assertTrue(postulacion.autoriza_datos)
        self.assertIsNotNone(postulacion.fecha_autorizacion)
        self.assertEqual(postulacion.politica_version, "1.0")

    def test_cp06_archivo_que_no_es_pdf_es_rechazado(self):
        """CP06: se rechaza por extensión, por firma interna y por tamaño."""
        casos = {
            "extension": archivo_no_pdf(),
            "firma": archivo_pdf_falso(),
            "tamano": archivo_pdf(kilobytes=2100),
        }
        for nombre, archivo in casos.items():
            with self.subTest(caso=nombre):
                respuesta = self.client.post(
                    self.url, self.datos_postulacion(hoja_de_vida=archivo)
                )
                self.assertEqual(respuesta.status_code, 200)
                self.assertIn(
                    "hoja_de_vida", respuesta.context["formulario"].errors
                )
        self.assertFalse(Postulacion.objetos.exists())

    def test_cp08_postulacion_duplicada_es_rechazada(self):
        """CP08: el mismo documento no se postula dos veces a una vacante."""
        self.client.post(self.url, self.datos_postulacion())
        respuesta = self.client.post(self.url, self.datos_postulacion())
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("documento", respuesta.context["formulario"].errors)
        self.assertEqual(Postulacion.objetos.count(), 1)

    def test_el_mismo_documento_si_puede_postularse_a_otra_vacante(self):
        self.client.post(self.url, self.datos_postulacion())
        self.vacante_pausada.reanudar()
        self.client.post(
            reverse("postulaciones:postularse", args=[self.vacante_pausada.slug]),
            self.datos_postulacion(),
        )
        self.assertEqual(Postulacion.objetos.count(), 2)

    def test_no_se_puede_postular_a_una_vacante_pausada(self):
        """CP14: el formulario de una vacante pausada no acepta datos."""
        respuesta = self.client.post(
            reverse("postulaciones:postularse", args=[self.vacante_pausada.slug]),
            self.datos_postulacion(),
        )
        self.assertEqual(respuesta.status_code, 404)


class PruebasBandeja(CasoBase):
    """CP11: filtros, búsqueda y orden de la bandeja de candidatos."""

    def setUp(self):
        super().setUp()
        self.ingresar_como(self.reclutador)
        self.cumple = self.crear_postulacion(
            nombres="Diana",
            documento="1111",
            anios_experiencia=5,
            nivel_estudios=NivelEstudios.POSGRADO,
            ciudad="Bogotá",
            aspiracion_salarial=2200000,
        )
        self.no_cumple = self.crear_postulacion(
            nombres="Julián",
            documento="2222",
            anios_experiencia=1,
            nivel_estudios=NivelEstudios.BACHILLER,
            ciudad="Cali",
            aspiracion_salarial=1500000,
        )

    def test_cp11_filtros_por_experiencia_y_estudios(self):
        """CP11: solo aparecen los candidatos que cumplen los dos filtros."""
        respuesta = self.client.get(
            reverse("postulaciones:candidatos"),
            {"experiencia_minima": 3, "nivel_estudios": NivelEstudios.PROFESIONAL},
        )
        self.assertEqual(respuesta.status_code, 200)
        candidatos = list(respuesta.context["candidatos"])
        self.assertIn(self.cumple, candidatos)
        self.assertNotIn(self.no_cumple, candidatos)
        self.assertEqual(respuesta.context["total_resultados"], 1)

    def test_el_filtro_de_estudios_incluye_los_niveles_superiores(self):
        """Un aspirante con posgrado cumple un requisito de nivel profesional."""
        self.assertIn(
            NivelEstudios.POSGRADO,
            NivelEstudios.iguales_o_superiores(NivelEstudios.PROFESIONAL),
        )

    def test_filtros_por_ciudad_estado_y_aspiracion(self):
        consulta = Postulacion.objetos.de_empresa(self.empresa)
        self.assertEqual(consulta.en_ciudad("cali").count(), 1)
        self.assertEqual(consulta.hasta_aspiracion(1600000).count(), 1)
        self.assertEqual(
            consulta.por_estado(Postulacion.Estado.RECIBIDO).count(), 2
        )
        self.assertEqual(consulta.buscar("Diana").count(), 1)

    def test_la_verificacion_de_ajuste_al_perfil(self):
        """RF09: el detalle indica si el aspirante cumple los requisitos."""
        self.assertTrue(self.cumple.cumple_requisitos)
        self.assertFalse(self.no_cumple.cumple_requisitos)

    def test_un_usuario_no_ve_candidatos_de_otra_empresa(self):
        """RNF02: cada empresa solo accede a su propia información."""
        from cuentas.models import Empresa, Usuario
        from vacantes.models import Vacante

        otra_empresa = Empresa.objetos.create(
            nombre="Otra Pyme S.A.S.",
            nit="900.999.111-2",
            ciudad="Pereira",
            correo_contacto="otra@pyme.co",
        )
        otra_vacante = Vacante.objetos.create(
            empresa=otra_empresa,
            titulo="Mensajero",
            descripcion="Reparto urbano.",
            ciudad="Pereira",
        )
        ajena = self.crear_postulacion(vacante=otra_vacante, documento="3333")
        respuesta = self.client.get(reverse("postulaciones:candidatos"))
        self.assertNotIn(ajena, list(respuesta.context["candidatos"]))
        detalle = self.client.get(
            reverse("postulaciones:candidato", args=[ajena.pk])
        )
        self.assertEqual(detalle.status_code, 404)


class PruebasEstadosYEntrevista(CasoBase):
    """CP12 y CP13: cambio de estado, historial, notificación y entrevista."""

    def setUp(self):
        super().setUp()
        self.postulacion = self.crear_postulacion()
        self.ingresar_como(self.reclutador)
        mail.outbox.clear()

    def test_cp12_cambio_a_entrevista_registra_historial_y_notifica(self):
        """CP12: la entrevista deja historial, notificación y correo."""
        fecha = self.manana(dias=4, hora=10)
        respuesta = self.client.post(
            reverse("postulaciones:agendar_entrevista", args=[self.postulacion.pk]),
            {
                "fecha_hora": fecha.strftime("%Y-%m-%dT%H:%M"),
                "lugar": "Calle 72 n.º 10-34, oficina 501",
                "modalidad": "PRESENCIAL",
                "observaciones": "Llevar documento de identidad.",
            },
            follow=True,
        )
        self.assertEqual(respuesta.status_code, 200)
        self.postulacion.refresh_from_db()
        self.assertEqual(self.postulacion.estado, Postulacion.Estado.ENTREVISTA)

        historial = HistorialEstado.objetos.filter(postulacion=self.postulacion)
        self.assertEqual(historial.count(), 1)
        self.assertEqual(historial.first().estado_anterior, Postulacion.Estado.RECIBIDO)
        self.assertEqual(historial.first().usuario, self.reclutador)

        self.assertEqual(
            Notificacion.objetos.filter(
                postulacion=self.postulacion, tipo=Notificacion.Tipo.CAMBIO_ESTADO
            ).count(),
            1,
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Entrevista", mail.outbox[0].subject)
        self.assertIsNotNone(self.postulacion.fecha_primer_contacto)

    def test_cp13_el_aspirante_consulta_su_proceso_con_la_fecha_correcta(self):
        """CP13: la fecha mostrada coincide con la agendada (hora local)."""
        fecha = self.manana(dias=5, hora=8)
        self.postulacion.agendar_entrevista(
            fecha_hora=fecha,
            lugar="Oficina principal",
            modalidad="PRESENCIAL",
            usuario=self.reclutador,
        )
        self.client.logout()
        respuesta = self.client.post(
            reverse("postulaciones:consultar"),
            {
                "radicado": self.postulacion.radicado,
                "documento": self.postulacion.documento,
            },
        )
        self.assertEqual(respuesta.status_code, 200)
        entrevista = respuesta.context["entrevista"]
        self.assertEqual(entrevista.fecha_local.date(), fecha.date())
        self.assertEqual(entrevista.fecha_local.hour, 8)
        self.assertContains(respuesta, "Entrevista")

    def test_cp22_la_consulta_exige_radicado_y_documento_correctos(self):
        """CP22: con datos que no coinciden no se revela información."""
        self.client.logout()
        respuesta = self.client.post(
            reverse("postulaciones:consultar"),
            {"radicado": self.postulacion.radicado, "documento": "0000000"},
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertIsNone(respuesta.context.get("postulacion"))
        self.assertTrue(respuesta.context["form"].errors)

    def test_el_cambio_de_estado_queda_en_el_historial_con_la_nota(self):
        respuesta = self.client.post(
            reverse("postulaciones:cambiar_estado", args=[self.postulacion.pk]),
            {"estado": Postulacion.Estado.EN_REVISION, "nota": "Perfil interesante."},
            follow=True,
        )
        self.assertEqual(respuesta.status_code, 200)
        registro = HistorialEstado.objetos.get(postulacion=self.postulacion)
        self.assertEqual(registro.estado_nuevo, Postulacion.Estado.EN_REVISION)
        self.assertEqual(registro.nota, "Perfil interesante.")

    def test_no_se_repite_el_mismo_estado(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            self.postulacion.cambiar_estado(Postulacion.Estado.RECIBIDO)

    def test_no_se_agenda_una_entrevista_en_el_pasado(self):
        from datetime import timedelta

        from django.utils import timezone

        respuesta = self.client.post(
            reverse("postulaciones:agendar_entrevista", args=[self.postulacion.pk]),
            {
                "fecha_hora": (timezone.localtime() - timedelta(days=1)).strftime(
                    "%Y-%m-%dT%H:%M"
                ),
                "lugar": "Oficina",
                "modalidad": "PRESENCIAL",
            },
            follow=True,
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(self.postulacion.entrevistas.count(), 0)

    def test_las_notificaciones_aparecen_en_su_modulo(self):
        """RF12: el módulo Notificaciones muestra los correos generados."""
        self.postulacion.cambiar_estado(
            Postulacion.Estado.EN_REVISION, usuario=self.reclutador
        )
        respuesta = self.client.get(reverse("postulaciones:notificaciones"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, self.postulacion.correo)


class PruebasRendimiento(CasoBase):
    """CP16: la bandeja responde con más de 1.000 hojas de vida."""

    CANTIDAD = 1000

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        from django.conf import settings
        from django.utils import timezone

        from nucleo.utilidades import generar_radicado

        lote = [
            Postulacion(
                vacante=cls.vacante,
                radicado=f"{generar_radicado('PR')}-{numero}",
                nombres=f"Candidato{numero}",
                apellidos="De Prueba",
                documento=f"9{numero:09d}",
                correo=f"prueba{numero}@correo.com",
                telefono="3000000000",
                ciudad="Bogotá",
                anios_experiencia=numero % 13,
                nivel_estudios=list(NivelEstudios)[numero % 5],
                aspiracion_salarial=1_400_000 + (numero % 40) * 50_000,
                hoja_de_vida="hojas_de_vida/pruebas/lote.pdf",
                autoriza_datos=True,
                politica_version=settings.TL_POLITICA_VERSION,
                fecha_autorizacion=timezone.now(),
            )
            for numero in range(cls.CANTIDAD)
        ]
        Postulacion.objetos.bulk_create(lote, batch_size=200)

    def test_cp16_los_filtros_responden_en_menos_de_tres_segundos(self):
        """CP16: el filtro sobre 1.000 hojas de vida cumple el RNF01."""
        self.assertGreaterEqual(Postulacion.objetos.count(), self.CANTIDAD)
        inicio = time.perf_counter()
        total = (
            Postulacion.objetos.de_empresa(self.empresa)
            .aplicar_filtros(
                experiencia_minima=3,
                nivel_estudios=NivelEstudios.PROFESIONAL,
                ciudad="Bogotá",
            )
            .count()
        )
        segundos = time.perf_counter() - inicio
        self.assertGreater(total, 0)
        self.assertLess(segundos, 3.0, "El filtro superó el límite del RNF01.")

    def test_la_bandeja_pagina_los_resultados(self):
        """La bandeja no descarga las 1.000 filas en una sola página."""
        self.ingresar_como(self.reclutador)
        respuesta = self.client.get(reverse("postulaciones:candidatos"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(len(respuesta.context["candidatos"]), 20)
        self.assertTrue(respuesta.context["page_obj"].has_next())


class PruebasPersistencia(CasoBase):
    """CP18: la información se conserva en la base de datos."""

    def test_cp18_los_datos_se_conservan_al_reabrir_la_conexion(self):
        """CP18: tras cerrar la conexión los registros siguen disponibles."""
        postulacion = self.crear_postulacion()
        identificador = postulacion.pk
        connection.close()  # simula un reinicio del cliente
        recuperada = Postulacion.objetos.get(pk=identificador)
        self.assertEqual(recuperada.radicado, postulacion.radicado)
        self.assertTrue(recuperada.autoriza_datos)
