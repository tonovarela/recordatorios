# Recordatorio de autorización de comisiones — imagen linux/amd64.
# Se construye y publica con ./publicar.sh X.Y.Z (ver "Ejecución con Docker" en LEEME.md).
FROM python:3.12-slim-bookworm

ENV TZ=America/Mexico_City \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Driver ODBC 18 de Microsoft (Debian 12) + zona horaria
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl gnupg ca-certificates tzdata \
 && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc \
      | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
 && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" \
      > /etc/apt/sources.list.d/mssql-release.list \
 && apt-get update \
 && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
 && apt-get purge -y curl gnupg && apt-get autoremove -y \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# /config/.env: configuración montada en solo lectura. /datos: registro, logs/ y vista_previa/.
# Los argumentos de "docker run" se agregan después (--fecha, --simular, --prueba).
ENTRYPOINT ["python", "main.py", "--env", "/config/.env", "--datos", "/datos"]
