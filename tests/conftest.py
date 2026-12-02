from fastapi.testclient import TestClient

def login_as(client: TestClient, email: str, password: str = "DemoPass@2026") -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login failed for {email}: {r.text}"
    data = r.json()
    return {"Authorization": f"Bearer {data['session_token']}", "X-CSRF-Token": data["csrf_token"]}
