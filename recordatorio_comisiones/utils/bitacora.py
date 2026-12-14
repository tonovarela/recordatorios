"""Configuración de la bitácora: archivo mensual en logs/ más salida a consola."""
import datetime as dt
import logging
import sys
from pathlib import Path


def configurar_bitacora(base: Path) -> None:
    carpeta = base / "logs"
    carpeta.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(carpeta / f"recordatorio_{dt.date.today():%Y%m}.log",
                                      encoding="utf-8"),
                  logging.StreamHandler(sys.stdout)])
