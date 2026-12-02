import os
import tempfile
import pytest
from fastapi.testclient import TestClient

# Point DB to a dedicated isolated test database before importing app
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["VNEXUS_DB_PATH"] = _tmp.name
os.environ["VNEXUS_RATE_LIMIT_AUTH_RPM"] = "500"
os.environ["VNEXUS_RATE_LIMIT_API_RPM"] = "5000"

from backend.app import config
from backend.app.main import app
from db.seed import seed_database

config.DB_PATH = _tmp.name
seed_database(_tmp.name)


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def login_as(client: TestClient, email: str, password: str = "DemoPass@2026") -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login failed for {email}: {r.text}"
    data = r.json()
    return {"Authorization": f"Bearer {data['session_token']}", "X-CSRF-Token": data["csrf_token"]}
