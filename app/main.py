"""Application entry point: `fastapi dev app/main.py`."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import models  # noqa: F401  (registers models on Base.metadata) 
from app.database import Base, engine
from app.graphql import graphql_router
from app.routes import router

STATIC_DIR = Path(__file__).parent / "static"


def create_tables() -> None:
    Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(title="API Capstone", lifespan=lifespan)
app.include_router(router)
app.include_router(graphql_router, prefix="/graphql")
# Mounted last so the API routes above take priority; serves static/index.html at "/".
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")
