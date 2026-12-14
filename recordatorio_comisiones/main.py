#!/usr/bin/env python3
"""
Recordatorio de autorización de comisiones — Litoprocess

Se ejecuta una vez al día (Programador de tareas / cron). Si la fecha de hoy
coincide con alguna fechaAperturaVendedor de calendarioCierres, envía un correo
a cada vendedor en ALTA de v_listAgentesComisiones con las fechas de apertura y
límite de ESA quincena (la que inicia en la fecha de apertura).

Uso:
    python main.py                                  # ejecución normal (hoy)
    python main.py --fecha 2026-12-16 --prueba      # cada correo a las cuentas de CORREO_PRUEBA
    python main.py --fecha 2026-12-16 --prueba yo@litoprocess.com,otro@litoprocess.com
                                                    # cada correo a esas cuentas (sin espacios),
                                                    # en lugar de las de CORREO_PRUEBA
    python main.py --env /ruta/otro.env             # otro archivo de configuración
    python main.py --datos /ruta/datos              # registro y logs/ en otra carpeta

En un envío real, cada correo lleva copia oculta a las direcciones de CORREO_CCO
del .env. Con --prueba no se aplica la copia oculta.

Códigos de salida: 0 correcto, 1 fallo de envío o quincena sin fecha límite,
2 error de configuración o de base de datos.
"""
import argparse
import datetime as dt
import logging
import sys
from functools import partial
from pathlib import Path

from repository.agentes_repository import AgentesRepository
from repository.calendario_repository import CalendarioRepository
from repository.conexion import ErrorBaseDatos, abrir_conexion
from repository.registro_envios_repository import RegistroEnviosRepository
from service.recordatorio_service import RecordatorioService
from utils.bitacora import configurar_bitacora
from utils.configuracion import ErrorConfiguracion, cargar_configuracion
from utils.correos import DireccionInvalida, parsear_direcciones

BASE = Path(__file__).resolve().parent


def _fecha(valor: str) -> dt.date:
    try:
        return dt.date.fromisoformat(valor)
    except ValueError:
        raise argparse.ArgumentTypeError(f"fecha inválida {valor!r}, usa AAAA-MM-DD") from None


def _direcciones(valor: str) -> tuple[str, ...]:
    try:
        direcciones = parsear_direcciones(valor)
    except DireccionInvalida as e:
        raise argparse.ArgumentTypeError(str(e)) from None
    if not direcciones:
        raise argparse.ArgumentTypeError("indica al menos una dirección de correo")
    return direcciones


def parsear_argumentos() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Recordatorio de autorización de comisiones")
    ap.add_argument("--fecha", type=_fecha, help="Fecha a procesar AAAA-MM-DD (por defecto hoy)")
    # Retirada: solo se reconoce para explicar qué usar en su lugar.
    ap.add_argument("--simular", action="store_true", help=argparse.SUPPRESS)
    # Sin valor: const=() significa "tomar las cuentas de CORREO_PRUEBA".
    ap.add_argument("--prueba", type=_direcciones, nargs="?", const=(), metavar="CORREO[,CORREO...]",
                    help="Prueba: envía cada correo a las cuentas de CORREO_PRUEBA o, si se indican, "
                         "a estas (separadas por coma y sin espacios). Sin copia oculta")
    ap.add_argument("--env", default=str(BASE / ".env"), metavar="RUTA",
                    help="Archivo de configuración (por defecto .env junto a main.py)")
    ap.add_argument("--datos", default=str(BASE), metavar="RUTA",
                    help="Carpeta para registro_envios.csv y logs/ (por defecto la de main.py)")
    args = ap.parse_args()
    if args.simular:
        ap.error("--simular se eliminó; usa --prueba (envía a las cuentas de CORREO_PRUEBA)")
    return args


def main() -> int:
    args = parsear_argumentos()
    datos = Path(args.datos)
    datos.mkdir(parents=True, exist_ok=True)
    configurar_bitacora(datos)

    try:
        cfg = cargar_configuracion(Path(args.env))
    except ErrorConfiguracion as e:
        logging.error("%s", e)
        return 2

    prueba = args.prueba
    if prueba == ():
        prueba = cfg.correo.prueba
        if not prueba:
            logging.error("--prueba sin direcciones y CORREO_PRUEBA está vacía en %s", args.env)
            return 2
    if prueba:
        logging.info("Modo prueba: correos a %s", ", ".join(prueba))

    hoy = args.fecha or dt.date.today()
    abrir = partial(abrir_conexion, cfg.bd)
    servicio = RecordatorioService(
        cfg,
        calendario=CalendarioRepository(abrir),
        agentes=AgentesRepository(abrir),
        registro=RegistroEnviosRepository(datos / "registro_envios.csv"),
    )

    try:
        return servicio.ejecutar(hoy, prueba=prueba)
    except ErrorBaseDatos as e:
        logging.error("%s", e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
