# Servicio de modelos (MUS y MDG) con su API REST. Contexto de construcción: raíz del repositorio.
FROM python:3.13.7-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY servicios/modelos/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 1000 -m gemelo && mkdir /datos && chown gemelo /datos
COPY gemelo/ gemelo/
COPY servicios/modelos/servicio.py .
USER gemelo
EXPOSE 8000
CMD ["python", "servicio.py"]
