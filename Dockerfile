FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/srv

# Install dependencies first so this layer is cached until requirements.txt changes.
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Run as an unprivileged user. The app writes app.db to its working directory,
# so /data is the working directory and is declared as a volume to keep the data.
RUN useradd --create-home appuser \
    && mkdir /data \
    && chown appuser:appuser /data
USER appuser
WORKDIR /data
VOLUME /data

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

# Seed (does nothing if the database already has data), then start the server.
CMD ["sh", "-c", "python -m app.seed && exec fastapi run /srv/app/main.py --port 8000"]
