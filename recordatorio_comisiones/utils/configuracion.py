"""Carga y validación de la configuración desde un archivo .env."""
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

from utils.correos import DireccionInvalida, parsear_direcciones

OBLIGATORIAS = ("DB_SERVIDOR", "DB_NOMBRE", "DB_USUARIO", "DB_CONTRASENA",
                "SMTP_SERVIDOR", "SMTP_PUERTO", "SMTP_USUARIO")

POR_DEFECTO = {
    "DB_DRIVER": "ODBC Driver 18 for SQL Server",
    "DB_PUERTO": "1433",
    "DB_CONFIAR_CERTIFICADO": "si",
    "SMTP_SEGURIDAD": "starttls",
    "SMTP_CONTRASENA": "",
    "SMTP_PAUSA_SEGUNDOS": "1",
    "CORREO_NOMBRE_REMITENTE": "Administracion Litoprocess",
    "CORREO_URL_SISTEMA": "",
    "CORREO_CONTACTO": "el área de Comisiones",
    "CORREO_CCO": "",
    "CORREO_PRUEBA": "",
}

SEGURIDADES = ("ssl", "starttls", "ninguna")


class ErrorConfiguracion(Exception):
    """El .env no existe, le faltan variables o tiene valores inválidos."""


@dataclass(frozen=True)
class ConfigBD:
    driver: str
    servidor: str
    puerto: int
    nombre: str
    usuario: str
    contrasena: str
    confiar_certificado: bool


@dataclass(frozen=True)
class ConfigSmtp:
    servidor: str
    puerto: int
    seguridad: str  # ssl | starttls | ninguna
    usuario: str
    contrasena: str
    pausa_segundos: float


@dataclass(frozen=True)
class ConfigCorreo:
    nombre_remitente: str
    url_sistema: str
    contacto: str
    cco: tuple[str, ...]   # () si CORREO_CCO está vacía o no existe
    prueba: tuple[str, ...]   # () si CORREO_PRUEBA está vacía o no existe


@dataclass(frozen=True)
class Configuracion:
    bd: ConfigBD
    smtp: ConfigSmtp
    correo: ConfigCorreo


def _entero(valores: dict, clave: str) -> int:
    try:
        return int(valores[clave])
    except ValueError:
        raise ErrorConfiguracion(f"{clave} debe ser un número entero: {valores[clave]!r}") from None


def _decimal(valores: dict, clave: str) -> float:
    try:
        return float(valores[clave])
    except ValueError:
        raise ErrorConfiguracion(f"{clave} debe ser un número: {valores[clave]!r}") from None


def _direcciones(valores: dict, clave: str) -> tuple[str, ...]:
    try:
        return parsear_direcciones(valores[clave])
    except DireccionInvalida as e:
        raise ErrorConfiguracion(f"{clave} contiene una dirección inválida: {e.direccion!r}") from None


def cargar_configuracion(ruta_env: Path) -> Configuracion:
    if not ruta_env.is_file():
        raise ErrorConfiguracion(f"No se encontró el archivo de configuración {ruta_env}")

    leidos = {k: (v or "").strip() for k, v in dotenv_values(ruta_env).items()}
    valores = {**POR_DEFECTO, **{k: v for k, v in leidos.items() if v or k not in POR_DEFECTO}}

    faltantes = [c for c in OBLIGATORIAS if not valores.get(c)]
    if faltantes:
        raise ErrorConfiguracion(f"Faltan variables obligatorias en {ruta_env}: {', '.join(faltantes)}")

    seguridad = valores["SMTP_SEGURIDAD"].lower()
    if seguridad not in SEGURIDADES:
        raise ErrorConfiguracion(
            f"SMTP_SEGURIDAD debe ser {', '.join(SEGURIDADES)}: {valores['SMTP_SEGURIDAD']!r}")

    cco = _direcciones(valores, "CORREO_CCO")
    prueba = _direcciones(valores, "CORREO_PRUEBA")

    return Configuracion(
        bd=ConfigBD(
            driver=valores["DB_DRIVER"],
            servidor=valores["DB_SERVIDOR"],
            puerto=_entero(valores, "DB_PUERTO"),
            nombre=valores["DB_NOMBRE"],
            usuario=valores["DB_USUARIO"],
            contrasena=valores["DB_CONTRASENA"],
            confiar_certificado=valores["DB_CONFIAR_CERTIFICADO"].lower() in ("si", "sí", "s", "yes", "true", "1"),
        ),
        smtp=ConfigSmtp(
            servidor=valores["SMTP_SERVIDOR"],
            puerto=_entero(valores, "SMTP_PUERTO"),
            seguridad=seguridad,
            usuario=valores["SMTP_USUARIO"],
            contrasena=valores["SMTP_CONTRASENA"],
            pausa_segundos=_decimal(valores, "SMTP_PAUSA_SEGUNDOS"),
        ),
        correo=ConfigCorreo(
            nombre_remitente=valores["CORREO_NOMBRE_REMITENTE"],
            url_sistema=valores["CORREO_URL_SISTEMA"],
            contacto=valores["CORREO_CONTACTO"],
            cco=cco,
            prueba=prueba,
        ),
    )
