FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 DEBUG=0
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY aqi_backend aqi_backend
COPY powerbi_exports powerbi_exports
COPY processed/model.json processed/model.json
RUN useradd -m app && chown -R app /app
USER app
WORKDIR /app/aqi_backend
EXPOSE 8000
CMD ["sh", "-c", "gunicorn aqi_backend.wsgi:application -b 0.0.0.0:${PORT:-8000} --workers 2 --threads 4 --preload --timeout 60"]
