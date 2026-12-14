"""Listas de direcciones de correo separadas por coma."""


class DireccionInvalida(ValueError):
    """Una dirección de la lista no contiene '@'."""

    def __init__(self, direccion: str):
        super().__init__(f"dirección inválida: {direccion!r}")
        self.direccion = direccion


def parsear_direcciones(texto: str) -> tuple[str, ...]:
    """'a@x.com, b@x.com,,' → ('a@x.com', 'b@x.com').
    Separa por coma, quita espacios, descarta vacíos y duplicados (sin distinguir mayúsculas),
    conserva el orden. Lanza DireccionInvalida si alguna no contiene '@'."""
    direcciones: list[str] = []
    vistas: set[str] = set()
    for parte in texto.split(","):
        direccion = parte.strip()
        if not direccion:
            continue
        if "@" not in direccion:
            raise DireccionInvalida(direccion)
        if direccion.lower() in vistas:
            continue
        vistas.add(direccion.lower())
        direcciones.append(direccion)
    return tuple(direcciones)
