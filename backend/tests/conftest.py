from unittest.mock import MagicMock
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings

# Only set dummy values if they are not already set in environment
if not settings.database_url:
    settings.database_url = "postgresql+psycopg://dummy:dummy@localhost/dummy"
if not settings.jwt_secret_key:
    settings.jwt_secret_key = "test-secret-key-for-jwt"

# Create in-memory SQLite database for testing using StaticPool to share connection
engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

# Patch get_engine in database module BEFORE importing app.main
import app.core.database
app.core.database.get_engine = lambda: engine

# Disable scheduler in testing
import app.core.scheduler
app.core.scheduler.configure_scheduler = MagicMock()
app.core.scheduler.shutdown_scheduler = MagicMock()

from app.main import app
from app.core.database import Base, get_db

# Testing session maker
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# Enable foreign key constraint support only on this SQLite test engine.
# Binding the listener to the Engine class would also affect live PostgreSQL
# engines created by migration tests.
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_database(monkeypatch):
    monkeypatch.setattr(settings, "email_enabled", False)
    monkeypatch.setattr(settings, "resend_api_key", "")
    monkeypatch.setattr("app.core.email.send_email", lambda *args, **kwargs: True)
    monkeypatch.setattr("app.email_utils.send_and_log_task", lambda *args, **kwargs: None)
    monkeypatch.setattr("app.api.assignments.send_and_log_task", lambda *args, **kwargs: None)
    monkeypatch.setattr("app.api.documents.send_and_log_task", lambda *args, **kwargs: None)
    monkeypatch.setattr("app.api.users.send_and_log_task", lambda *args, **kwargs: None)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db():
    database = TestingSessionLocal()
    try:
        yield database
    finally:
        database.close()
