"""Shared fixtures: every test gets its own empty in-memory database."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, enable_sqlite_foreign_keys, get_db
from app.main import app


@pytest.fixture
def session_factory():
    # In-memory SQLite; StaticPool keeps one connection so all sessions see the same data.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    event.listen(engine, "connect", enable_sqlite_foreign_keys)  # match the dev database
    Base.metadata.create_all(bind=engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def db(session_factory):
    """A session on the test database, for arranging data inside a test."""
    with session_factory() as session:
        yield session


@pytest.fixture
def client(session_factory):
    def override_get_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    # Not used as a context manager, so the app's lifespan (which creates
    # tables in the dev database) never runs.
    yield TestClient(app)
    app.dependency_overrides.clear()
