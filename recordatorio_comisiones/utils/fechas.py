"""Formato de fechas en español, sin depender del locale del sistema."""
import datetime as dt

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def fecha_larga(f: dt.date) -> str:
    """Ej.: 'miércoles 16 de diciembre de 2026'."""
    return f"{DIAS[f.weekday()]} {f.day} de {MESES[f.month - 1]} de {f.year}"
