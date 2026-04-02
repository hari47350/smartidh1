from fastapi.testclient import TestClient
import pytest

def test_add_document_endpoint(client: TestClient, test_db):
    """
    Test the add document endpoint by logging in a user, creating a document payload, and posting it to the endpoint.
    Asserts that the response status code is 200 and that the response json contains the key "ok" with value True.
    """
    test_db["users"].insert_one({"email":"bob@test.com","password":"1234","tenant_id":"tenant_test"})
    login_resp = client.post("/auth/login", json={"email":"bob@test.com","password":"1234"})
    token = login_resp.json()["token"]

    payload = {"title":"Doc","text":"Test doc","embedding":[0.1,0.2,0.3]}
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.post("/documents/", json=payload, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
