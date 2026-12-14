"""Lectura del calendario de cierres (calendarioCierres)."""
import datetime as dt
from typing import Callable

from repository.conexion import consultar
from repository.modelos import Quincena

SQL_QUINCENA_QUE_ABRE = (
    "SELECT TOP 1 anio, mes, quincena, fechaAperturaVendedor, fechaLimiteVendedor "
    "FROM calendarioCierres "
    "WHERE CAST(fechaAperturaVendedor AS date) = ? "
    "ORDER BY anio, mes, quincena"
)


def _a_fecha(valor) -> dt.date | None:
    if valor is None:
        return None
    if isinstance(valor, dt.datetime):
        return valor.date()
    return valor


class CalendarioRepository:
    def __init__(self, abrir_conexion: Callable[[], object]):
        self._abrir = abrir_conexion

    def quincena_que_abre(self, fecha: dt.date) -> Quincena | None:
        """La quincena cuya fechaAperturaVendedor es `fecha`, o None si ese día no abre ninguna."""
        filas = consultar(self._abrir, SQL_QUINCENA_QUE_ABRE, fecha)
        if not filas:
            return None
        anio, mes, quincena, apertura, limite = filas[0]
        return Quincena(anio=int(anio), mes=int(mes), quincena=int(quincena),
                        apertura=_a_fecha(apertura), limite=_a_fecha(limite))
