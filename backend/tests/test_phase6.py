import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_login_success():
    response = client.post("/api/auth/login", json={"account_id": "ACCT-001"})
    assert response.status_code == 200
    data = response.json()
    assert "token" in data
    assert data["account_id"] == "ACCT-001"
    assert "session_id" in data

def test_login_invalid():
    response = client.post("/api/auth/login", json={"account_id": "INVALID"})
    assert response.status_code == 400

def test_chat_unauthorized():
    response = client.post("/api/chat", json={"message": "hello", "session_id": "123"})
    assert response.status_code == 401

# Further tests for /api/chat and /api/actions would require mocking the LLM and the DB state,
# but testing these guarantees the API routes are properly registered, Pydantic models are working,
# and dependency injection (like get_account_ctx) functions as expected for missing auth headers.
