import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, pool
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.main import app

# In-memory SQLite for tests (avoids Windows file locking)
TEST_DB_URL = "sqlite:///:memory:"

engine = create_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
    poolclass=pool.StaticPool,
)
TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="session", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client():
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_headers(client):
    """Register a test user and return auth headers."""
    client.post("/api/v1/auth/register", json={
        "email": "pytest@nutrilens.dev",
        "password": "testpass123",
    })
    res = client.post("/api/v1/auth/login", json={
        "email": "pytest@nutrilens.dev",
        "password": "testpass123",
    })
    token = res.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}
