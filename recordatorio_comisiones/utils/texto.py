"""Utilidades de texto."""


def nombre_propio(nombre: str) -> str:
    """'JUAN  PÉREZ' → 'Juan Pérez'."""
    return " ".join(p.capitalize() for p in nombre.split())
