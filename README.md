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
