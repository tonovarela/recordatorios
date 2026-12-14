"""Lectura de vendedores (v_listAgentesComisiones)."""
from typing import Callable

from repository.conexion import consultar
from repository.modelos import Vendedor

SQL_VENDEDORES_ALTA = (
    "SELECT nombreAgente, correo "
    "FROM v_listAgentesComisiones "
    "WHERE estatus = 'ALTA' "
    "ORDER BY nombreAgente"
)


class AgentesRepository:
    def __init__(self, abrir_conexion: Callable[[], object]):
        self._abrir = abrir_conexion

    def vendedores_alta(self) -> list[Vendedor]:
        """Todos los vendedores en ALTA, tengan o no correo válido."""
        return [Vendedor(nombre=(nombre or "").strip(), correo=(correo or "").strip())
                for nombre, correo in consultar(self._abrir, SQL_VENDEDORES_ALTA)]
