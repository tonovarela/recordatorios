"""Conexión a SQL Server con pyodbc (solo lectura)."""
from contextlib import closing
from typing import Callable

from utils.configuracion import ConfigBD


class ErrorBaseDatos(Exception):
    """No se pudo conectar o consultar la base. El mensaje nunca incluye la contraseña."""


def _valor_odbc(valor: str) -> str:
    """Encierra un valor entre llaves para que ';', '=' o '}' no rompan la cadena de conexión."""
    return "{" + valor.replace("}", "}}") + "}"


def _sin_contrasena(texto: str, contrasena: str) -> str:
    return texto.replace(contrasena, "***") if contrasena else texto


def abrir_conexion(cfg_bd: ConfigBD):
    """Abre una conexión nueva. Quien la recibe es responsable de cerrarla."""
    try:
        import pyodbc  # pip install pyodbc (requiere el driver ODBC de Microsoft)
    except ImportError as e:
        raise ErrorBaseDatos(f"No se pudo cargar pyodbc: {e}") from None

    partes = [
        f"DRIVER={_valor_odbc(cfg_bd.driver)}",
        f"SERVER={cfg_bd.servidor},{cfg_bd.puerto}",
        f"DATABASE={_valor_odbc(cfg_bd.nombre)}",
        f"UID={_valor_odbc(cfg_bd.usuario)}",
        f"PWD={_valor_odbc(cfg_bd.contrasena)}",
    ]
    if cfg_bd.confiar_certificado:
        partes.append("TrustServerCertificate=yes")

    try:
        return pyodbc.connect(";".join(partes), autocommit=True, timeout=15)
    except pyodbc.Error as e:
        detalle = _sin_contrasena(" ".join(str(a) for a in e.args), cfg_bd.contrasena)
        raise ErrorBaseDatos(
            f"No se pudo conectar a {cfg_bd.servidor},{cfg_bd.puerto} base {cfg_bd.nombre} "
            f"con el driver '{cfg_bd.driver}': {detalle}") from None


def consultar(abrir: Callable[[], object], sql: str, *parametros) -> list:
    """Abre una conexión, ejecuta la consulta, devuelve todas las filas y cierra la conexión."""
    import pyodbc

    with closing(abrir()) as conexion:
        try:
            cursor = conexion.cursor()
            cursor.execute(sql, *parametros)
            return cursor.fetchall()
        except pyodbc.Error as e:
            raise ErrorBaseDatos(f"Error al consultar la base: {' '.join(str(a) for a in e.args)}") from None
