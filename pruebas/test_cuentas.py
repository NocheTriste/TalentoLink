"""
Casos de prueba de registro, ingreso y control de acceso.

CP01, CP02, CP09, CP10, CP15 y CP21 de la Tabla de verificación.
"""

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Empresa, Usuario

from .base import CLAVE_VALIDA, CasoBase


class PruebasRegistro(TestCase):
    """CP01 y CP02: registro de la empresa y política de contraseñas."""

    def datos(self, **extra):
        datos = {
            "nombre": "Panadería La Espiga S.A.S.",
            "nit": "901.555.222-1",
            "sector": Empresa.Sector.COMERCIO,
            "ciudad": "Bucaramanga",
            "direccion": "Carrera 27 n.º 36-20",
            "telefono": "607 6701234",
            "correo_contacto": "contacto@laespiga.co",
            "nombres": "Sandra",
            "apellidos": "Patiño",
            "correo": "sandra@laespiga.co",
            "password1": "Espiga2026pan",
            "password2": "Espiga2026pan",
        }
        datos.update(extra)
        return datos

    def test_cp01_registro_de_empresa_e_inicio_de_sesion(self):
        """CP01: la empresa queda creada con su administrador y sesión activa."""
        respuesta = self.client.post(
            reverse("cuentas:registrar"), self.datos(), follow=True
        )
        self.assertEqual(respuesta.status_code, 200)
        empresa = Empresa.objetos.get(nit="901.555.222-1")
        usuario = Usuario.objetos.get(correo="sandra@laespiga.co")
        self.assertEqual(usuario.empresa, empresa)
        self.assertTrue(usuario.es_administrador)
        self.assertEqual(respuesta.context["user"], usuario)
        self.assertNotEqual(usuario.password, "Espiga2026pan")  # contraseña resumida

    def test_cp02_registro_rechaza_contrasena_debil(self):
        """CP02: una contraseña corta o sin números no se acepta."""
        for clave in ["123", "clave", "panaderia"]:
            with self.subTest(clave=clave):
                respuesta = self.client.post(
                    reverse("cuentas:registrar"),
                    self.datos(password1=clave, password2=clave),
                )
                self.assertEqual(respuesta.status_code, 200)
                self.assertTrue(respuesta.context["form"].errors)
                self.assertFalse(
                    Usuario.objetos.filter(correo="sandra@laespiga.co").exists()
                )


class PruebasIngreso(CasoBase):
    """CP09, CP10 y CP21: ingreso, bloqueo temporal y duración de la sesión."""

    def test_cp10_inicio_de_sesion_del_administrador(self):
        """CP10: el administrador ingresa y llega al panel de su empresa."""
        respuesta = self.client.post(
            reverse("cuentas:ingresar"),
            {"correo": "admin@andina.co", "password": CLAVE_VALIDA},
            follow=True,
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["user"], self.administrador)
        self.assertContains(respuesta, self.empresa.nombre)

    def test_cp09_bloqueo_tras_cinco_intentos_fallidos(self):
        """CP09: al quinto intento fallido la cuenta se bloquea temporalmente."""
        for _ in range(settings.TL_MAX_INTENTOS_INGRESO):
            self.client.post(
                reverse("cuentas:ingresar"),
                {"correo": "admin@andina.co", "password": "clave-incorrecta"},
            )
        usuario = Usuario.objetos.get(pk=self.administrador.pk)
        self.assertTrue(usuario.esta_bloqueado)
        self.assertGreaterEqual(
            usuario.intentos_fallidos, settings.TL_MAX_INTENTOS_INGRESO
        )

        respuesta = self.client.post(
            reverse("cuentas:ingresar"),
            {"correo": "admin@andina.co", "password": CLAVE_VALIDA},
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_ingreso_correcto_reinicia_el_contador(self):
        """El contador de intentos vuelve a cero después de un ingreso válido."""
        self.client.post(
            reverse("cuentas:ingresar"),
            {"correo": "admin@andina.co", "password": "clave-incorrecta"},
        )
        self.assertEqual(
            Usuario.objetos.get(pk=self.administrador.pk).intentos_fallidos, 1
        )
        self.client.post(
            reverse("cuentas:ingresar"),
            {"correo": "admin@andina.co", "password": CLAVE_VALIDA},
        )
        self.assertEqual(
            Usuario.objetos.get(pk=self.administrador.pk).intentos_fallidos, 0
        )

    def test_cp21_la_sesion_expira_a_los_treinta_minutos(self):
        """CP21: la configuración cierra la sesión por inactividad (RNF02)."""
        self.assertEqual(settings.SESSION_COOKIE_AGE, 30 * 60)
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)


class PruebasRoles(CasoBase):
    """CP15: el rol reclutador no accede a las opciones del administrador."""

    def test_cp15_reclutador_no_accede_a_usuarios_ni_crea_vacantes(self):
        self.ingresar_como(self.reclutador)
        for ruta in [
            reverse("cuentas:usuarios"),
            reverse("cuentas:crear_usuario"),
            reverse("vacantes:crear"),
            reverse("cuentas:empresa"),
        ]:
            with self.subTest(ruta=ruta):
                self.assertEqual(self.client.get(ruta).status_code, 403)

    def test_el_reclutador_si_gestiona_candidatos(self):
        self.ingresar_como(self.reclutador)
        for ruta in [
            reverse("postulaciones:candidatos"),
            reverse("reportes:reportes"),
            reverse("postulaciones:notificaciones"),
        ]:
            with self.subTest(ruta=ruta):
                self.assertEqual(self.client.get(ruta).status_code, 200)

    def test_el_administrador_crea_reclutadores(self):
        """RF03: el administrador agrega usuarios a su empresa."""
        self.ingresar_como(self.administrador)
        respuesta = self.client.post(
            reverse("cuentas:crear_usuario"),
            {
                "nombres": "Mónica",
                "apellidos": "Beltrán",
                "correo": "monica@andina.co",
                "rol": Usuario.Rol.RECLUTADOR,
                "password1": "Andina2026monica",
            },
            follow=True,
        )
        self.assertEqual(respuesta.status_code, 200)
        nuevo = Usuario.objetos.get(correo="monica@andina.co")
        self.assertEqual(nuevo.empresa, self.empresa)
        self.assertFalse(nuevo.es_administrador)

    def test_el_administrador_quita_el_acceso(self):
        """RF03: desactivar un usuario impide que vuelva a ingresar."""
        self.ingresar_como(self.administrador)
        self.client.post(
            reverse("cuentas:cambiar_estado_usuario", args=[self.reclutador.pk])
        )
        self.assertFalse(Usuario.objetos.get(pk=self.reclutador.pk).activo)
