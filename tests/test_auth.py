def test_login_success(test_app, mongo_client):
    """Test successful login returns 200 and JWT token."""

    # Seed a test user in the test DB
    mongo_client["users"].insert_one({
        "email": "testuser@example.com",
        "password": "1234",
        "tenant_id": "tenant_acme"
    })

    # Monkeypatch auth.db to use test DB
    from backend.routes import auth
    auth.db = mongo_client

    response = test_app.post("/auth/login", json={
        "email": "testuser@example.com",
        "password": "1234"
    })

    assert response.status_code == 200
    data = response.json()
    assert "token" in data


def test_login_fail(test_app, mongo_client):
    """Test failed login returns 401."""

    # Ensure DB is empty
    from backend.routes import auth
    auth.db = mongo_client

    response = test_app.post("/auth/login", json={
        "email": "wrong@example.com",
        "password": "1234"
    })

    assert response.status_code == 401
