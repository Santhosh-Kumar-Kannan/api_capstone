"""Application entry point: `fastapi dev app/main.py`."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import models  # noqa: F401  (registers models on Base.metadata)
from app.database import Base, engine
from app.graphql import graphql_router
from app.routes import router


def create_tables() -> None:
    Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(title="API Capstone", lifespan=lifespan)
app.include_router(router)
app.include_router(graphql_router, prefix="/graphql")
