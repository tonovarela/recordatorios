"""Registro local de envíos (CSV) para no repetir correos del mismo periodo."""
import csv
import datetime as dt
from pathlib import Path

from repository.modelos import Quincena, Vendedor

COLUMNAS = ["fecha_hora", "periodo", "nombre", "correo", "resultado", "detalle"]


class RegistroEnviosRepository:
    def __init__(self, ruta: Path):
        self._ruta = ruta

    def ya_enviados(self, quincena: Quincena) -> set[str]:
        """Correos (en minúsculas) que ya quedaron ENVIADO en el periodo de la quincena."""
        if not self._ruta.exists():
            return set()
        with open(self._ruta, encoding="utf-8", newline="") as fh:
            return {r["correo"].lower() for r in csv.DictReader(fh)
                    if r["periodo"] == quincena.periodo and r["resultado"] == "ENVIADO"}

    def registrar(self, quincena: Quincena, vendedor: Vendedor, resultado: str, detalle: str = "") -> None:
        nuevo = not self._ruta.exists()
        with open(self._ruta, "a", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            if nuevo:
                w.writerow(COLUMNAS)
            w.writerow([dt.datetime.now().isoformat(timespec="seconds"), quincena.periodo,
                        vendedor.nombre, vendedor.correo, resultado, detalle])
