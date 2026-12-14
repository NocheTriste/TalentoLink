"""
Carga los datos de demostración del prototipo.

Reproduce el escenario descrito en la Actividad 4: la empresa ficticia
Comercializadora Andina S.A.S. con cinco vacantes (tres abiertas, una
pausada y una cerrada) y 38 postulaciones en distintos estados, para que
la evaluación con las empresas piloto pueda hacerse sin cargar datos.

Uso:
    python manage.py semilla
    python manage.py semilla --reiniciar
"""

import random
from datetime import timedelta

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from cuentas.models import Empresa, Usuario
from nucleo.opciones import Modalidad, NivelEstudios, TipoContrato
from nucleo.pdf import generar_pdf
from postulaciones.models import Entrevista, HistorialEstado, Notificacion, Postulacion
from vacantes.models import Vacante

NOMBRES = [
    "Laura", "Carlos", "Diana", "Andrés", "Mónica", "Julián", "Paola",
    "Felipe", "Sandra", "Óscar", "Natalia", "Jorge", "Camila", "Luis",
    "Adriana", "Mauricio", "Tatiana", "Édgar", "Yuri", "Hernán",
]
APELLIDOS = [
    "Ramírez", "Gómez", "Torres", "Cárdenas", "Molina", "Beltrán",
    "Quintero", "Suárez", "Rojas", "Patiño", "Castaño", "Mejía",
    "Ospina", "Navarro", "Vargas", "Lozano", "Pineda", "Arango",
]
CIUDADES = ["Bogotá", "Medellín", "Cali", "Barranquilla", "Bucaramanga", "Pereira"]

VACANTES = [
    {
        "titulo": "Auxiliar contable",
        "ciudad": "Bogotá",
        "descripcion": "Apoyo en la causación de facturas, conciliaciones bancarias "
                       "y elaboración de informes mensuales para la gerencia.",
        "requisitos": "Manejo de Excel intermedio y de un software contable. "
                      "Disponibilidad inmediata.",
        "experiencia_minima": 2,
        "nivel_estudios": NivelEstudios.TECNOLOGO,
        "salario_minimo": 1800000,
        "salario_maximo": 2300000,
        "estado": Vacante.Estado.ABIERTA,
    },
    {
        "titulo": "Asesor comercial externo",
        "ciudad": "Medellín",
        "descripcion": "Visita a clientes del canal tradicional, apertura de zona y "
                       "cumplimiento de la cuota mensual de ventas.",
        "requisitos": "Experiencia en ventas de consumo masivo. Moto propia deseable.",
        "experiencia_minima": 1,
        "nivel_estudios": NivelEstudios.BACHILLER,
        "salario_minimo": 1500000,
        "salario_maximo": 2000000,
        "estado": Vacante.Estado.ABIERTA,
    },
    {
        "titulo": "Analista de talento humano",
        "ciudad": "Bogotá",
        "descripcion": "Responsable de los procesos de selección, contratación y "
                       "bienestar laboral de la compañía.",
        "requisitos": "Profesional en psicología o administración. Conocimiento de "
                      "la normativa laboral colombiana.",
        "experiencia_minima": 3,
        "nivel_estudios": NivelEstudios.PROFESIONAL,
        "salario_minimo": 3200000,
        "salario_maximo": 4000000,
        "estado": Vacante.Estado.ABIERTA,
    },
    {
        "titulo": "Auxiliar de bodega",
        "ciudad": "Cali",
        "descripcion": "Alistamiento de pedidos, inventarios cíclicos y cargue de "
                       "mercancía.",
        "requisitos": "Curso de manejo de montacargas vigente.",
        "experiencia_minima": 1,
        "nivel_estudios": NivelEstudios.BACHILLER,
        "salario_minimo": 1423500,
        "salario_maximo": 1600000,
        "estado": Vacante.Estado.PAUSADA,
    },
    {
        "titulo": "Desarrollador de software junior",
        "ciudad": "Bogotá",
        "descripcion": "Desarrollo y mantenimiento de la plataforma interna de la "
                       "compañía con Python y Django.",
        "requisitos": "Conocimiento de Python, HTML, CSS y control de versiones.",
        "experiencia_minima": 1,
        "nivel_estudios": NivelEstudios.PROFESIONAL,
        "salario_minimo": 3000000,
        "salario_maximo": 3800000,
        "estado": Vacante.Estado.CERRADA,
    },
]


class Command(BaseCommand):
    """Comando de administración ``semilla``."""

    help = "Crea la empresa, los usuarios, las vacantes y las postulaciones de demostración."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reiniciar",
            action="store_true",
            help="Borra los datos de demostración antes de crearlos de nuevo.",
        )
        parser.add_argument(
            "--postulaciones",
            type=int,
            default=38,
            help="Número de postulaciones de demostración (38 por omisión).",
        )

    @transaction.atomic
    def handle(self, *args, **opciones):
        random.seed(2026)  # datos reproducibles entre ejecuciones
        if opciones["reiniciar"]:
            self._reiniciar()

        empresa = self._crear_empresa()
        administrador, reclutador = self._crear_usuarios(empresa)
        vacantes = self._crear_vacantes(empresa, administrador)
        self._crear_postulaciones(vacantes, reclutador, opciones["postulaciones"])

        self.stdout.write(self.style.SUCCESS("Datos de demostración creados."))
        self.stdout.write("  Administrador: admin@andina.co / Demo2026andina")
        self.stdout.write("  Reclutador:    reclutador@andina.co / Demo2026andina")

    # ----------------------------------------------------------------- #
    def _reiniciar(self):
        Notificacion.objetos.all().delete()
        Entrevista.objetos.all().delete()
        HistorialEstado.objetos.all().delete()
        Postulacion.objetos.all().delete()
        Vacante.objetos.all().delete()
        Usuario.objetos.filter(is_superuser=False).delete()
        Empresa.objetos.all().delete()
        self.stdout.write("Datos anteriores eliminados.")

    def _crear_empresa(self) -> Empresa:
        empresa, creada = Empresa.objetos.get_or_create(
            nit="900.123.456-7",
            defaults={
                "nombre": "Comercializadora Andina S.A.S.",
                "sector": Empresa.Sector.COMERCIO,
                "ciudad": "Bogotá",
                "direccion": "Calle 72 n.º 10-34, oficina 501",
                "telefono": "601 7452100",
                "correo_contacto": "talentohumano@andina.co",
            },
        )
        self.stdout.write(("Empresa creada: " if creada else "Empresa existente: ") + empresa.nombre)
        return empresa

    def _crear_usuarios(self, empresa):
        datos = [
            ("admin@andina.co", "Erolin Yedicza", "Angel Lemus", Usuario.Rol.ADMINISTRADOR),
            ("reclutador@andina.co", "Andrés Felipe", "Campo Serna", Usuario.Rol.RECLUTADOR),
        ]
        usuarios = []
        for correo, nombres, apellidos, rol in datos:
            usuario = Usuario.objetos.filter(correo=correo).first()
            if usuario is None:
                usuario = Usuario.objetos.create_user(
                    correo=correo,
                    password="Demo2026andina",
                    nombres=nombres,
                    apellidos=apellidos,
                    empresa=empresa,
                    rol=rol,
                )
            usuarios.append(usuario)
        return usuarios

    def _crear_vacantes(self, empresa, administrador):
        creadas = []
        for posicion, datos in enumerate(VACANTES):
            vacante = Vacante.objetos.filter(
                empresa=empresa, titulo=datos["titulo"]
            ).first()
            if vacante is None:
                vacante = Vacante(
                    empresa=empresa,
                    creada_por=administrador,
                    modalidad=random.choice(list(Modalidad)),
                    tipo_contrato=TipoContrato.TERMINO_FIJO,
                    cupos=random.randint(1, 3),
                    **datos,
                )
                vacante.fecha_publicacion = timezone.now() - timedelta(
                    days=30 - posicion * 4
                )
                if datos["estado"] == Vacante.Estado.CERRADA:
                    vacante.fecha_cierre = timezone.now() - timedelta(days=3)
                vacante.save()
            creadas.append(vacante)
        self.stdout.write(f"Vacantes de demostración: {len(creadas)}")
        return creadas

    def _crear_postulaciones(self, vacantes, usuario, cantidad):
        estados = (
            [Postulacion.Estado.RECIBIDO] * 14
            + [Postulacion.Estado.EN_REVISION] * 10
            + [Postulacion.Estado.ENTREVISTA] * 7
            + [Postulacion.Estado.DESCARTADO] * 5
            + [Postulacion.Estado.CONTRATADO] * 2
        )
        documento = 1_010_200_300
        creadas = 0
        for indice in range(cantidad):
            vacante = vacantes[indice % len(vacantes)]
            documento += random.randint(17, 9_000)
            nombres = random.choice(NOMBRES)
            apellidos = f"{random.choice(APELLIDOS)} {random.choice(APELLIDOS)}"
            postulacion = Postulacion(
                vacante=vacante,
                nombres=nombres,
                apellidos=apellidos,
                documento=str(documento),
                correo=f"{nombres.lower()}.{indice}@correo.com",
                telefono=f"3{random.randint(10, 29)} {random.randint(2000000, 9999999)}",
                ciudad=random.choice(CIUDADES),
                anios_experiencia=random.randint(0, 9),
                nivel_estudios=random.choice(list(NivelEstudios)),
                aspiracion_salarial=random.choice(
                    [1500000, 1800000, 2200000, 2800000, 3500000, 4200000]
                ),
                autoriza_datos=True,
            )
            contenido = generar_pdf(
                [
                    f"Nombre: {nombres} {apellidos}",
                    f"Documento: {documento}",
                    f"Cargo al que aspira: {vacante.titulo}",
                    f"Experiencia: {postulacion.anios_experiencia} anos",
                    "Documento de prueba generado por el comando semilla.",
                ],
                titulo="Hoja de vida (datos ficticios)",
            )
            postulacion.hoja_de_vida.save(
                f"hv_{documento}.pdf", ContentFile(contenido), save=False
            )
            postulacion.creado_en = timezone.now() - timedelta(
                days=random.randint(1, 25), hours=random.randint(0, 23)
            )
            postulacion.save()

            estado = estados[indice % len(estados)]
            if estado != Postulacion.Estado.RECIBIDO:
                postulacion.cambiar_estado(
                    estado, usuario=usuario, nota="Registro de demostración."
                )
            if estado == Postulacion.Estado.ENTREVISTA:
                postulacion.agendar_entrevista(
                    fecha_hora=timezone.now()
                    + timedelta(days=random.randint(1, 10), hours=random.randint(1, 6)),
                    lugar="Calle 72 n.º 10-34, oficina 501",
                    modalidad=Modalidad.PRESENCIAL,
                    usuario=usuario,
                )
            creadas += 1
        self.stdout.write(f"Postulaciones de demostración: {creadas}")
