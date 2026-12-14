"""Estructuras de datos que el repository entrega al service."""
import datetime as dt
from dataclasses import dataclass


@dataclass(frozen=True)
class Vendedor:
    nombre: str  # viene de v_listAgentesComisiones.nombreAgente
    correo: str  # "" si la columna es NULL


@dataclass(frozen=True)
class Quincena:
    anio: int
    mes: int
    quincena: int  # 1 o 2
    apertura: dt.date
    limite: dt.date | None  # None si fechaLimiteVendedor es NULL

    @property
    def periodo(self) -> str:
        """Clave del registro de envíos, ej. '2026-12-Q2'."""
        return f"{self.anio}-{self.mes:02d}-Q{self.quincena}"
