# Receta del contenedor de la app «Tutor de la nube» (v2.1.1)
# Imagen base: Python 3.11 en versión liviana (slim)
FROM python:3.11-slim

LABEL org.opencontainers.image.title="Tutor de la Nube — USTA" \
      org.opencontainers.image.description="App educativa de Computación en la Nube (Maestría en Ciencia de Datos, Universidad Santo Tomás)" \
      org.opencontainers.image.version="2.1.1" \
      org.opencontainers.image.authors="Karol Romero, Daniela Suárez, Diana Dorado, Christian Gómez"

# Sin archivos .pyc y con mensajes inmediatos en los registros de Render
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLCONFIGDIR=/tmp/matplotlib

# Carpeta de trabajo dentro del contenedor
WORKDIR /app

# Primero las dependencias: si no cambian, Docker reutiliza esta capa
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Después, el código de la app y los recursos gráficos institucionales
COPY . .

# Usuario sin privilegios de administrador (buena práctica de seguridad)
RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser

# Puerto por defecto; Render lo reemplaza con la variable PORT
EXPOSE 7860

# Verificación de salud sin dependencias extra (stdlib Python)
HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"7860\")}/', timeout=4)" || exit 1

CMD ["python", "app.py"]
