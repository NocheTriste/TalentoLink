"""
Casos de prueba de las vacantes y del portal público.

CP03, CP04 y CP14 de la Tabla de verificación.
"""

from django.core.exceptions import ValidationError
from django.urls import reverse

from nucleo.opciones import NivelEstudios
from vacantes.models import Vacante

from .base import CasoBase


class PruebasPublicacion(CasoBase):
    """CP03 y CP04: publicación de vacantes y validación del salario."""

    def datos(self, **extra):
        datos = {
            "titulo": "Analista de talento humano",
            "descripcion": "Procesos de selección y bienestar laboral.",
            "requisitos": "Profesional en psicología o administración.",
            "ciudad": "Bogotá",
            "modalidad": "PRESENCIAL",
            "tipo_contrato": "INDEFINIDO",
            "experiencia_minima": 3,
            "nivel_estudios": NivelEstudios.PROFESIONAL,
            "salario_minimo": 3200000,
            "salario_maximo": 4000000,
            "cupos": 1,
        }
        datos.update(extra)
        return datos

    def test_cp03_la_vacante_publicada_aparece_en_el_portal(self):
        """CP03: una vacante nueva queda visible en el portal público."""
        self.ingresar_como(self.administrador)
        respuesta = self.client.post(
            reverse("vacantes:crear"), self.datos(), follow=True
        )
        self.assertEqual(respuesta.status_code, 200)
        vacante = Vacante.objetos.get(titulo="Analista de talento humano")
        self.assertTrue(vacante.esta_abierta)
        self.assertIsNotNone(vacante.fecha_publicacion)
        self.assertTrue(vacante.slug)

        self.client.logout()
        portal = self.client.get(reverse("portal:ofertas"))
        self.assertContains(portal, "Analista de talento humano")
        detalle = self.client.get(vacante.get_absolute_url())
        self.assertEqual(detalle.status_code, 200)

    def test_cp04_salario_minimo_mayor_que_maximo_es_rechazado(self):
        """CP04: el rango salarial incoherente no se guarda."""
        self.ingresar_como(self.administrador)
        respuesta = self.client.post(
            reverse("vacantes:crear"),
            self.datos(salario_minimo=4000000, salario_maximo=2000000),
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("salario_maximo", respuesta.context["form"].errors)
        self.assertFalse(
            Vacante.objetos.filter(titulo="Analista de talento humano").exists()
        )

    def test_la_validacion_del_salario_tambien_opera_en_el_modelo(self):
        """La regla vive en el modelo, de modo que aplica en cualquier capa."""
        vacante = Vacante(
            empresa=self.empresa,
            titulo="Cargo de prueba",
            descripcion="Descripción",
            ciudad="Bogotá",
            salario_minimo=5000000,
            salario_maximo=1000000,
        )
        with self.assertRaises(ValidationError):
            vacante.full_clean()


class PruebasEstadosVacante(CasoBase):
    """CP14: ciclo de vida de la vacante (pausar, reanudar y cerrar)."""

    def test_cp14_vacante_pausada_deja_de_aparecer_en_el_portal(self):
        """CP14: al pausar la vacante desaparece del portal y da 404."""
        self.ingresar_como(self.administrador)
        self.client.post(
            reverse("vacantes:accion", args=[self.vacante.pk, "pausar"])
        )
        self.vacante.refresh_from_db()
        self.assertEqual(self.vacante.estado, Vacante.Estado.PAUSADA)

        self.client.logout()
        portal = self.client.get(reverse("portal:ofertas"))
        self.assertNotContains(portal, "Auxiliar contable")
        self.assertEqual(
            self.client.get(self.vacante.get_absolute_url()).status_code, 404
        )

    def test_la_vacante_se_reanuda_y_vuelve_a_ser_visible(self):
        self.vacante_pausada.reanudar()
        self.assertTrue(self.vacante_pausada.esta_abierta)
        respuesta = self.client.get(reverse("portal:ofertas"))
        self.assertContains(respuesta, "Auxiliar de bodega")

    def test_al_cerrar_la_vacante_se_registra_la_fecha(self):
        self.vacante.cerrar()
        self.vacante.refresh_from_db()
        self.assertEqual(self.vacante.estado, Vacante.Estado.CERRADA)
        self.assertIsNotNone(self.vacante.fecha_cierre)

    def test_una_accion_desconocida_no_se_ejecuta(self):
        with self.assertRaises(ValidationError):
            self.vacante.aplicar_accion("eliminar")

    def test_el_enlace_propio_de_cada_vacante_es_unico(self):
        """RF05: dos vacantes con el mismo título reciben enlaces distintos."""
        otra = Vacante.objetos.create(
            empresa=self.empresa,
            titulo=self.vacante.titulo,
            descripcion="Otra vacante con el mismo nombre.",
            ciudad=self.vacante.ciudad,
        )
        self.assertNotEqual(otra.slug, self.vacante.slug)
