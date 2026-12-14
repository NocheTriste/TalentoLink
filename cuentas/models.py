"""
Modelos de empresas y usuarios.

Aquí se concreta la herencia del modelo de datos: ``Empresa`` y ``Usuario``
extienden ``ModeloBase`` y, en el caso del usuario, también las clases
``AbstractBaseUser`` y ``PermissionsMixin`` de Django. Esa combinación
permite reemplazar por completo el modelo de usuario del framework sin
perder el manejo de contraseñas ni el sistema de permisos.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.urls import reverse
from django.utils import timezone

from nucleo.models import ModeloBase


class Empresa(ModeloBase):
    """Pyme suscrita a TalentoLink. Es la raíz de todos los datos (RF01)."""

    class Sector(models.TextChoices):
        COMERCIO = "COMERCIO", "Comercio"
        SERVICIOS = "SERVICIOS", "Servicios"
        MANUFACTURA = "MANUFACTURA", "Manufactura"
        TECNOLOGIA = "TECNOLOGIA", "Tecnología"
        CONSTRUCCION = "CONSTRUCCION", "Construcción"
        OTRO = "OTRO", "Otro"

    nombre = models.CharField("razón social", max_length=150)
    nit = models.CharField("NIT", max_length=20, unique=True)
    sector = models.CharField(
        max_length=20, choices=Sector.choices, default=Sector.OTRO
    )
    ciudad = models.CharField(max_length=80)
    direccion = models.CharField("dirección", max_length=150, blank=True)
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    correo_contacto = models.EmailField("correo de contacto")
    activa = models.BooleanField(default=True)

    class Meta(ModeloBase.Meta):
        verbose_name = "empresa"
        verbose_name_plural = "empresas"
        ordering = ["nombre"]

    # ----------------------------------------------------------------- #
    # Comportamiento
    # ----------------------------------------------------------------- #
    def etiqueta(self) -> str:
        """Sobrescribe el método de ModeloBase (polimorfismo)."""
        return self.nombre

    def vacantes_abiertas(self):
        """Vacantes visibles hoy en el portal público (RF05)."""
        return self.vacantes.publicas()

    def total_postulaciones(self) -> int:
        """Cantidad de hojas de vida recibidas por la empresa."""
        from postulaciones.models import Postulacion

        return Postulacion.objetos.filter(vacante__empresa=self).count()

    def get_absolute_url(self) -> str:
        return reverse("cuentas:empresa")


class UsuarioManager(BaseUserManager):
    """
    Administrador del modelo ``Usuario``.

    Encapsula la creación de usuarios para que la contraseña siempre pase
    por la función de resumen (hash) y nunca se guarde en texto plano.
    """

    use_in_migrations = True

    def _crear(self, correo, password, **extra):
        if not correo:
            raise ValueError("El correo es obligatorio.")
        correo = self.normalize_email(correo).lower()
        usuario = self.model(correo=correo, **extra)
        usuario.set_password(password)
        usuario.full_clean(exclude=["password", "last_login"])
        usuario.save(using=self._db)
        return usuario

    def create_user(self, correo, password=None, **extra):
        """Crea un usuario de empresa con el rol indicado."""
        extra.setdefault("rol", Usuario.Rol.RECLUTADOR)
        extra.setdefault("es_staff", False)
        extra.setdefault("is_superuser", False)
        return self._crear(correo, password, **extra)

    def create_superuser(self, correo, password=None, **extra):
        """Crea el usuario técnico que administra el sitio de Django."""
        extra.update(
            {"es_staff": True, "is_superuser": True, "rol": Usuario.Rol.ADMINISTRADOR}
        )
        if not extra.get("nombres"):
            extra["nombres"] = "Administrador"
        if not extra.get("apellidos"):
            extra["apellidos"] = "del sistema"
        return self._crear(correo, password, **extra)

    def administradores(self):
        """Usuarios con rol de administrador de empresa."""
        return self.filter(rol=Usuario.Rol.ADMINISTRADOR)


class Usuario(AbstractBaseUser, PermissionsMixin, ModeloBase):
    """
    Usuario de una empresa. El correo reemplaza al nombre de usuario.

    Implementa las reglas de seguridad del RNF02: bloqueo temporal después
    de cinco intentos fallidos y permisos distintos según el rol (CP09, CP15).
    """

    class Rol(models.TextChoices):
        ADMINISTRADOR = "ADMIN", "Administrador"
        RECLUTADOR = "RECLUTADOR", "Reclutador"

    correo = models.EmailField("correo electrónico", unique=True)
    nombres = models.CharField(max_length=80)
    apellidos = models.CharField(max_length=80)
    empresa = models.ForeignKey(
        Empresa,
        on_delete=models.CASCADE,
        related_name="usuarios",
        null=True,
        blank=True,
    )
    rol = models.CharField(max_length=15, choices=Rol.choices, default=Rol.RECLUTADOR)
    activo = models.BooleanField("activo", default=True)
    es_staff = models.BooleanField("acceso al sitio de administración", default=False)
    intentos_fallidos = models.PositiveSmallIntegerField(default=0, editable=False)
    bloqueado_hasta = models.DateTimeField(null=True, blank=True, editable=False)

    objetos = UsuarioManager()

    USERNAME_FIELD = "correo"
    REQUIRED_FIELDS = ["nombres", "apellidos"]

    class Meta(ModeloBase.Meta):
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
        ordering = ["apellidos", "nombres"]

    # ----------------------------------------------------------------- #
    # Compatibilidad con django.contrib.auth
    # ----------------------------------------------------------------- #
    @property
    def is_active(self) -> bool:
        """Alias en inglés que exige el framework; expone el campo ``activo``."""
        return self.activo

    @property
    def is_staff(self) -> bool:
        return self.es_staff

    # ----------------------------------------------------------------- #
    # Identificación
    # ----------------------------------------------------------------- #
    @property
    def nombre_completo(self) -> str:
        return f"{self.nombres} {self.apellidos}".strip()

    def get_full_name(self) -> str:
        return self.nombre_completo

    def get_short_name(self) -> str:
        return self.nombres

    def etiqueta(self) -> str:
        return f"{self.nombre_completo} ({self.get_rol_display()})"

    # ----------------------------------------------------------------- #
    # Reglas de autorización por rol (CP15)
    # ----------------------------------------------------------------- #
    @property
    def es_administrador(self) -> bool:
        return self.rol == self.Rol.ADMINISTRADOR

    def puede_gestionar_vacantes(self) -> bool:
        """Solo el administrador publica, edita, pausa o cierra vacantes (RF04)."""
        return self.es_administrador

    def puede_gestionar_usuarios(self) -> bool:
        """Solo el administrador agrega reclutadores o quita accesos (RF03)."""
        return self.es_administrador

    def puede_gestionar_candidatos(self) -> bool:
        """Los dos roles trabajan la bandeja de candidatos (RF08, RF10)."""
        return self.rol in (self.Rol.ADMINISTRADOR, self.Rol.RECLUTADOR)

    # ----------------------------------------------------------------- #
    # Bloqueo por intentos fallidos (RNF02, CP09)
    # ----------------------------------------------------------------- #
    @property
    def esta_bloqueado(self) -> bool:
        return self.bloqueado_hasta is not None and self.bloqueado_hasta > timezone.now()

    def registrar_intento_fallido(self) -> None:
        """Suma un intento y bloquea la cuenta al llegar al máximo permitido."""
        self.intentos_fallidos += 1
        if self.intentos_fallidos >= settings.TL_MAX_INTENTOS_INGRESO:
            self.bloqueado_hasta = timezone.now() + timedelta(
                minutes=settings.TL_MINUTOS_BLOQUEO
            )
        self.save(update_fields=["intentos_fallidos", "bloqueado_hasta"])

    def reiniciar_intentos(self) -> None:
        """Limpia el contador después de un ingreso correcto."""
        if self.intentos_fallidos or self.bloqueado_hasta:
            self.intentos_fallidos = 0
            self.bloqueado_hasta = None
            self.save(update_fields=["intentos_fallidos", "bloqueado_hasta"])
