#!/usr/bin/env bash
# Construye la imagen linux/amd64 del recordatorio y la sube a Docker Hub como <tag> y latest.
# Después crea el tag git local v<tag> (no lo sube al remoto) e indica qué tag poner en el
# docker-compose.yml del servidor (/home/docker/recordatorio-comisiones) y la línea de cron.
#
# Uso:     ./publicar.sh X.Y.Z
# Requiere haber hecho "docker login" antes. El repositorio de Docker Hub se toma de
# DOCKER_REPO (por defecto tonovarela/recordatorio-comisiones).
#
# Códigos de salida: 0 publicado, 1 validación de git o error de build/push, 2 uso incorrecto.
set -euo pipefail

readonly PLATAFORMA="linux/amd64"
readonly RUTA_SERVIDOR="/home/docker/recordatorio-comisiones"
DOCKER_REPO="${DOCKER_REPO:-tonovarela/recordatorio-comisiones}"

uso() {
    echo "Uso: $0 X.Y.Z" >&2
    echo "  Ejemplo: $0 1.0.0" >&2
    echo "  Repositorio de destino: \$DOCKER_REPO (por defecto tonovarela/recordatorio-comisiones)" >&2
}

# 1. Exactamente un argumento.
if [[ $# -ne 1 ]]; then
    uso
    exit 2
fi
TAG="$1"

# 2. El tag debe ser X.Y.Z numérico (rechaza "latest" y cualquier otro texto).
if [[ ! "$TAG" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "Error: el tag '$TAG' no es válido; debe tener la forma X.Y.Z con números (por ejemplo 1.0.0)." >&2
    uso
    exit 2
fi

# El contexto de build es la carpeta del script, sin importar desde dónde se ejecute.
cd "$(dirname "${BASH_SOURCE[0]}")"

# 3. recordatorio_comisiones/ no debe tener cambios sin commit.
if ! cambios="$(git status --porcelain -- . 2>&1)"; then
    echo "Error: no se pudo consultar el estado de git:" >&2
    echo "$cambios" >&2
    exit 1
fi
if [[ -n "$cambios" ]]; then
    echo "Error: hay cambios sin commit en recordatorio_comisiones/. Haz commit antes de publicar:" >&2
    echo "$cambios" >&2
    exit 1
fi

# 4. El tag git v<tag> no debe existir todavía.
if git rev-parse -q --verify "refs/tags/v$TAG" >/dev/null; then
    echo "Error: el tag git v$TAG ya existe. Usa un número de versión nuevo." >&2
    exit 1
fi

# 5. Construir para linux/amd64 y subir <tag> y latest.
echo "Construyendo y subiendo $DOCKER_REPO:$TAG y $DOCKER_REPO:latest ($PLATAFORMA)..."
if ! docker buildx build --platform "$PLATAFORMA" \
        -t "$DOCKER_REPO:$TAG" -t "$DOCKER_REPO:latest" --push .; then
    echo "Error: falló la construcción o la subida de la imagen." >&2
    echo "Revisa que Docker esté corriendo y que hayas hecho 'docker login' con una cuenta que pueda escribir en $DOCKER_REPO." >&2
    exit 1
fi

# 6. Tag git local sobre HEAD, solo después de un push exitoso.
git tag "v$TAG"

# 7. Resumen.
echo
echo "Publicado:"
echo "  $DOCKER_REPO:$TAG"
echo "  $DOCKER_REPO:latest"
echo "Tag git local creado: v$TAG (no se subió al remoto)."
echo
echo "Para usarla en el servidor, en $RUTA_SERVIDOR/docker-compose.yml cambia la línea image: a:"
echo "    image: $DOCKER_REPO:$TAG"
echo "Después pruébala:"
echo "    docker compose -f $RUTA_SERVIDOR/docker-compose.yml run --rm -T recordatorio --fecha AAAA-MM-DD --prueba"
echo
echo "Línea de cron (crontab -e en el servidor; no cambia entre versiones):"
echo "0 8 * * * docker compose -f $RUTA_SERVIDOR/docker-compose.yml run --rm -T recordatorio >> $RUTA_SERVIDOR/datos/cron.log 2>&1"
