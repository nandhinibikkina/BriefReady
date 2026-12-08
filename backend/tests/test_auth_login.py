import os
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ["MONGODB_URI"] = "mongodb://127.0.0.1:27017"
os.environ["MONGODB_DB_NAME"] = "briefready_test_suite"
os.environ["AI_MODE"] = "rule_based"

from app.main import app  # noqa: E402
from app.database import close_mongo_connection, connect_to_mongo, get_db  # noqa: E402
from app.services.auth_service import hash_password, new_id, utc_now_iso  # noqa: E402


@pytest_asyncio.fixture(scope="function")
async def client():
    await connect_to_mongo()
    db = get_db()
    for col in ["users", "projects", "project_requests", "feature_proposals", "clarifications", "activity_logs", "notifications"]:
        await db[col].delete_many({})

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    await close_mongo_connection()


@pytest.mark.asyncio
async def test_client_and_freelancer_login_validation_and_error_messages(client: AsyncClient):
    # 1. Register Client & Freelancer with real password (including special characters)
    c_reg = await client.post(
        "/api/auth/register",
        json={
            "name": "Client Auth User",
            "email": "Client.Auth@Example.com",
            "password": "MySecret#Password1",
            "role": "client",
            "company": "AuthCorp",
        },
    )
    assert c_reg.status_code == 201

    f_reg = await client.post(
        "/api/auth/register",
        json={
            "name": "Freelancer Auth User",
            "email": "Freelancer.Auth@Example.com",
            "password": "Dev#Password2",
            "role": "freelancer",
            "title": "Full Stack Developer",
            "skills": ["React", "FastAPI"],
            "experience": "4 years",
            "experience_years": 4,
        },
    )
    assert f_reg.status_code == 201

    # 2. Login with case-insensitive email & accidental leading/trailing spaces
    c_login = await client.post(
        "/api/auth/login",
        json={"email": "  CLIENT.AUTH@example.COM  ", "password": "MySecret#Password1"},
    )
    assert c_login.status_code == 200
    c_data = c_login.json()
    assert c_data["user"]["role"] == "client"
    assert c_data["access_token"]

    # Protected route verification for Client
    c_me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {c_data['access_token']}"})
    assert c_me.status_code == 200
    assert c_me.json()["role"] == "client"
    c_dash = await client.get("/api/dashboard/stats", headers={"Authorization": f"Bearer {c_data['access_token']}"})
    assert c_dash.status_code == 200

    # Freelancer login
    f_login = await client.post(
        "/api/auth/login",
        json={"email": " freelancer.auth@example.com ", "password": "Dev#Password2"},
    )
    assert f_login.status_code == 200
    f_data = f_login.json()
    assert f_data["user"]["role"] == "freelancer"
    f_dash = await client.get("/api/dashboard/stats", headers={"Authorization": f"Bearer {f_data['access_token']}"})
    assert f_dash.status_code == 200

    # 3. Password must NOT be trimmed or modified
    pw_space = await client.post(
        "/api/auth/login",
        json={"email": "client.auth@example.com", "password": " MySecret#Password1 "},
    )
    assert pw_space.status_code == 401
    assert pw_space.json()["detail"] == "Invalid email or password."

    # 4. Incorrect password -> 401 "Invalid email or password."
    wrong_pw = await client.post(
        "/api/auth/login",
        json={"email": "client.auth@example.com", "password": "WrongPassword999"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.json()["detail"] == "Invalid email or password."

    # 5. Non-existent account -> 404 "Account not found."
    not_found = await client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "Password123!"},
    )
    assert not_found.status_code == 404
    assert not_found.json()["detail"] == "Account not found."

    # 6. Legacy / pre-existing DB record compatibility:
    #    - mixed-case email stored in DB
    #    - $2y$ bcrypt prefix
    db = get_db()
    now = utc_now_iso()
    legacy_hash = hash_password("LegacyPass!23").replace("$2b$", "$2y$", 1)
    await db.users.insert_one(
        {
            "id": new_id(),
            "name": "Legacy Mixed Case",
            "email": "Legacy.User@Example.COM",
            "password_hash": legacy_hash,
            "role": "FREELANCER",
            "skills": ["Python"],
            "created_at": now,
            "updated_at": now,
        }
    )
    legacy_login = await client.post(
        "/api/auth/login",
        json={"email": "legacy.user@example.com", "password": "LegacyPass!23"},
    )
    assert legacy_login.status_code == 200
    assert legacy_login.json()["user"]["role"] == "freelancer"

    # 7. Inactive account -> 403 "Account inactive."
    await db.users.insert_one(
        {
            "id": new_id(),
            "name": "Inactive User",
            "email": "inactive@example.com",
            "password_hash": hash_password("Pass123!"),
            "role": "client",
            "is_active": False,
            "created_at": now,
            "updated_at": now,
        }
    )
    inactive_login = await client.post(
        "/api/auth/login",
        json={"email": "inactive@example.com", "password": "Pass123!"},
    )
    assert inactive_login.status_code == 403
    assert inactive_login.json()["detail"] == "Account inactive."
