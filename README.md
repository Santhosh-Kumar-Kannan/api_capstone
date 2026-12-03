# API Capstone

FastAPI application exposing REST and GraphQL (Strawberry) over SQLAlchemy, with a
single-page frontend (`app/static/index.html`) served by the same app.

## Setup

Requires Python 3.11 or newer.

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed
fastapi dev app/main.py
```

- Web page: http://127.0.0.1:8000/
- REST docs: http://127.0.0.1:8000/docs
- GraphQL: http://127.0.0.1:8000/graphql

## Run with Docker

No Python setup needed, only Docker:

```
docker compose up --build
```

The container seeds the database on first start and serves the app at
http://127.0.0.1:8000/. Data is kept in a Docker volume, so it survives
`docker compose down`; use `docker compose down -v` to delete it and start fresh.

Without Compose:

```
docker build -t api-capstone .
docker run -p 8000:8000 -v api-data:/data api-capstone
```
