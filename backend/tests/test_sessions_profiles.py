"""Session lifecycle, account boundaries, and business profile integration tests."""

from datetime import datetime, timedelta, timezone

from bson import Decimal128, ObjectId
from app.core.config import get_settings
from app.core.security import create_token, read_token
from app.modules import create_admin

AUTH = "/api/v1/auth"
BUSINESS = "/api/v1/businesses/me"
PASSWORD = "StrongPassword123!"


def register(client, email="owner@example.com", **extra):
    return client.post(f"{AUTH}/register", json={
        "email": email, "full_name": "Profile Owner", "password": PASSWORD, **extra,
    })


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def refresh_cookie(client):
    return client.cookies.get("tenderlens_refresh")


def test_public_role_injection_and_untrusted_browser_origins(client, mock_db):
    rejected = register(client, role="admin")
    assert rejected.status_code == 422
    assert PASSWORD not in rejected.text
    assert mock_db.users.count_documents({}) == 0

    for endpoint in ("register", "login", "refresh", "logout"):
        response = client.post(f"{AUTH}/{endpoint}", headers={"Origin": "https://untrusted.example"})
        assert response.status_code == 403
        assert "set-cookie" not in response.headers


def test_rotation_replay_and_logout(client, mock_db):
    registered = register(client)
    assert registered.status_code == 201
    access = registered.json()["access_token"]
    original = refresh_cookie(client)
    cookie_header = registered.headers["set-cookie"]
    assert "HttpOnly" in cookie_header and "SameSite=strict" in cookie_header
    assert "Path=/api/v1/auth" in cookie_header
    assert "refresh_token" not in registered.json()
    assert client.get(f"{AUTH}/me", headers=bearer(original)).status_code == 401
    assert client.post(f"{AUTH}/refresh", headers={"Cookie": f"tenderlens_refresh={access}"}).status_code == 401

    rotated = client.post(f"{AUTH}/refresh", headers={"Cookie": f"tenderlens_refresh={original}"})
    assert rotated.status_code == 200
    assert refresh_cookie(client) != original
    next_access = rotated.json()["access_token"]
    assert client.get(f"{AUTH}/me", headers=bearer(next_access)).status_code == 200

    replay = client.post(f"{AUTH}/refresh", headers={"Cookie": f"tenderlens_refresh={original}"})
    assert replay.status_code == 401
    assert client.get(f"{AUTH}/me", headers=bearer(access)).status_code == 401
    assert client.get(f"{AUTH}/me", headers=bearer(next_access)).status_code == 401

    login = client.post(f"{AUTH}/login", json={"email": "owner@example.com", "password": PASSWORD})
    second_session = login.json()["access_token"]
    active_cookie = refresh_cookie(client)
    assert client.post(f"{AUTH}/logout").status_code == 204
    assert refresh_cookie(client) is None
    assert client.post(f"{AUTH}/logout").status_code == 204
    assert client.get(f"{AUTH}/me", headers=bearer(second_session)).status_code == 401
    assert client.post(f"{AUTH}/refresh", headers={"Cookie": f"tenderlens_refresh={active_cookie}"}).status_code == 401


def test_expiration_current_role_and_deactivation(client, mock_db, monkeypatch):
    monkeypatch.setattr(get_settings(), "APP_ENV", "production")
    registration = register(client)
    assert "Secure" in registration.headers["set-cookie"]
    token = registration.json()["access_token"]
    identity = read_token(token, "access")
    assert identity is not None
    expired = create_token(identity, "access", datetime.now(timezone.utc) - timedelta(seconds=5))
    assert client.get(f"{AUTH}/me", headers=bearer(expired)).status_code == 401
    expired_refresh = create_token(identity, "refresh", datetime.now(timezone.utc) - timedelta(seconds=5))
    assert client.post(f"{AUTH}/refresh", headers={"Cookie": f"tenderlens_refresh={expired_refresh}"}).status_code == 401

    mock_db.users.update_one({"_id": identity.user_id}, {"$set": {"role": "admin"}})
    assert client.get("/api/v1/admin/overview", headers=bearer(token)).status_code == 200
    assert client.get(BUSINESS, headers=bearer(token)).status_code == 403
    mock_db.users.update_one({"_id": identity.user_id}, {"$set": {"is_active": False}})
    assert client.get(f"{AUTH}/me", headers=bearer(token)).status_code == 403
    assert client.post(f"{AUTH}/login", json={"email": "owner@example.com", "password": PASSWORD}).status_code == 401


def test_profile_creation_update_and_owner_isolation(client, mock_db):
    owner = register(client).json()
    owner_headers = bearer(owner["access_token"])
    profile = {
        "name": " Acme Works ", "business_type": "Private limited", "industry": "Engineering",
        "products": ["Panels"], "services": ["Installation"], "locations": ["Pune"],
        "experience_years": 8, "annual_turnover_inr": "1234567890123456.78",
        "certifications": ["ISO 9001"], "technical_capabilities": ["Design"],
        "preferred_tender_min_inr": "1000.00", "preferred_tender_max_inr": "3000.00",
        "preferred_locations": ["Mumbai"], "registration_status": "msme",
    }
    assert client.get(BUSINESS).status_code == 401
    assert client.get(BUSINESS, headers=owner_headers).status_code == 404
    assert client.put(BUSINESS, headers=owner_headers, json=profile).status_code == 404
    rejected = client.post(BUSINESS, headers=owner_headers, json={**profile, "preferred_tender_max_inr": "100"})
    assert rejected.status_code == 422
    assert client.post(BUSINESS, headers=owner_headers, json={**profile, "experience_years": True}).status_code == 422
    created = client.post(BUSINESS, headers=owner_headers, json=profile)
    assert created.status_code == 201
    saved = created.json()
    assert saved == {**profile, "name": "Acme Works", **{k: saved[k] for k in (
        "id", "created_at", "updated_at", "other_registration",
    )}}
    assert mock_db.businesses.find_one()["annual_turnover_inr"] == Decimal128("1234567890123456.78")
    assert client.post(BUSINESS, headers=owner_headers, json=profile).status_code == 409

    visitor = register(client, "visitor@example.com").json()
    visitor_headers = bearer(visitor["access_token"])
    assert client.get(BUSINESS, headers=visitor_headers, params={"user_id": owner["user"]["id"]}).status_code == 404
    assert client.get(f"/api/v1/businesses/{saved['id']}", headers=visitor_headers).status_code == 404
    assert client.put(BUSINESS, headers=visitor_headers, json={**profile, "user_id": owner["user"]["id"]}).status_code == 422
    assert client.put(BUSINESS, headers=visitor_headers, json=profile).status_code == 404

    updated = client.put(BUSINESS, headers=owner_headers, json={"name": "Acme Engineering"})
    assert updated.status_code == 200
    assert updated.json()["id"] == saved["id"]
    assert updated.json()["created_at"] == saved["created_at"]
    assert updated.json()["annual_turnover_inr"] is None
    assert client.get(BUSINESS, headers=owner_headers).json() == updated.json()


def test_admin_command_creates_an_admin_without_promoting_existing_users(client, mock_db, monkeypatch):
    existing = register(client).json()["user"]
    monkeypatch.setattr(create_admin, "getpass", lambda _: PASSWORD)
    monkeypatch.setattr(create_admin, "mongo_manager", type("Manager", (), {
        "connect": staticmethod(lambda: mock_db), "close": staticmethod(lambda: None),
    })())
    import sys
    monkeypatch.setattr(sys, "argv", ["create_admin", "--full-name", "Ops Admin", "--email", existing["email"]])
    assert create_admin.main() == 1
    assert mock_db.users.find_one({"_id": ObjectId(existing["id"])})["role"] == "customer"

    monkeypatch.setattr(sys, "argv", ["create_admin", "--full-name", "Ops Admin", "--email", "ops@example.com"])
    assert create_admin.main() == 0
    saved = mock_db.users.find_one({"email": "ops@example.com"})
    assert saved["password_hash"].startswith("$argon2id$")
    login = client.post(f"{AUTH}/login", json={"email": saved["email"], "password": PASSWORD})
    assert login.json()["user"]["role"] == "admin"
    assert client.get("/api/v1/admin/overview", headers=bearer(login.json()["access_token"])).status_code == 200
