"""Tests for health, Argon2/JWT auth, and role-based access control."""

from datetime import datetime, timezone

from app.core.security import hash_password


def test_health_endpoint(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "tenderlens-api"
    assert data["database"] == "connected"


def test_customer_register_login_and_me(client):
    register_res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Aarav Mehta",
            "email": "aarav@example.com",
            "password": "StrongPassword123!",
            "company_name": "Mehta Infra Pvt Ltd",
        },
    )
    assert register_res.status_code == 201
    reg_data = register_res.json()
    assert reg_data["token_type"] == "bearer"
    assert reg_data["user"]["role"] == "customer"
    assert reg_data["user"]["email"] == "aarav@example.com"

    # Duplicate email returns 409
    dup_res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Aarav Mehta",
            "email": "aarav@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert dup_res.status_code == 409

    # Login succeeds
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "aarav@example.com", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    # /auth/me returns profile
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["company_name"] == "Mehta Infra Pvt Ltd"

    # Customer cannot access admin overview
    admin_res = client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {token}"})
    assert admin_res.status_code == 403


def test_admin_rbac_allows_admin_user(client, mock_db):
    mock_db["users"].insert_one(
        {
            "full_name": "Platform Admin",
            "email": "admin@tenderlens.in",
            "password_hash": hash_password("AdminPass123!"),
            "role": "admin",
            "company_name": "TenderLens Ops",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
        }
    )

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@tenderlens.in", "password": "AdminPass123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    admin_res = client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {token}"})
    assert admin_res.status_code == 200
    assert admin_res.json()["users_count"] == 1


def test_invalid_credentials_and_missing_token(client):
    unauth_res = client.get("/api/v1/auth/me")
    assert unauth_res.status_code == 401

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401
