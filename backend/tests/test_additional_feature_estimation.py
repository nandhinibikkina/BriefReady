import os
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ["MONGODB_URI"] = "mongodb://127.0.0.1:27017"
os.environ["MONGODB_DB_NAME"] = "briefready_test_suite"
os.environ["AI_MODE"] = "rule_based"

from app.main import app  # noqa: E402
from app.database import close_mongo_connection, connect_to_mongo, get_db  # noqa: E402


@pytest_asyncio.fixture(scope="function")
async def client():
    await connect_to_mongo()
    db = get_db()
    for col in [
        "users",
        "project_requests",
        "projects",
        "project_briefs",
        "clarifications",
        "clarification_questions",
        "clarification_answers",
        "deliverables",
        "feature_proposals",
        "scope_versions",
        "scope_changes",
        "scope_approvals",
        "project_requirements",
        "extracted_requirements",
        "llm_analysis_history",
        "project_conversation_history",
        "budget_estimations",
        "notifications",
        "activity_logs",
    ]:
        await db[col].delete_many({})

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    await close_mongo_connection()


async def _setup_project(client: AsyncClient, *, budget: float = 16000.0):
    f1 = await client.post(
        "/api/auth/register",
        json={
            "name": "Aarav Dev",
            "email": "aarav.dev@test.com",
            "password": "Password123!",
            "role": "freelancer",
            "title": "Full Stack Engineer",
            "skills": ["React", "FastAPI", "MongoDB"],
        },
    )
    assert f1.status_code == 201
    f1_hdrs = {"Authorization": f"Bearer {f1.json()['access_token']}"}

    f2 = await client.post(
        "/api/auth/register",
        json={
            "name": "Other Freelancer",
            "email": "other.dev@test.com",
            "password": "Password123!",
            "role": "freelancer",
        },
    )
    f2_hdrs = {"Authorization": f"Bearer {f2.json()['access_token']}"}

    c1 = await client.post(
        "/api/auth/register",
        json={
            "name": "Meera Client",
            "email": "meera.client@test.com",
            "password": "Password123!",
            "role": "client",
            "company": "Meera Store",
        },
    )
    assert c1.status_code == 201
    c1_hdrs = {"Authorization": f"Bearer {c1.json()['access_token']}"}

    proj = await client.post(
        "/api/projects",
        headers=f1_hdrs,
        json={
            "name": "Meera E-Commerce",
            "client_name": "Meera Client",
            "client_email": "meera.client@test.com",
            "description": "Product catalog and shopping cart storefront.",
            "currency": "₹",
            "budget": budget,
            "duration_days": 20,
        },
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]

    await client.put(
        f"/api/projects/{pid}/brief",
        headers=f1_hdrs,
        json={
            "raw_client_request": "Build product catalog and shopping cart.",
            "ai_mode": "rule_based",
            "ai_model": "briefready-nlp-v1",
            "brief": {
                "project_overview": "E-Commerce storefront",
                "confirmed_requirements": ["Product catalog", "Shopping cart"],
                "deliverables_checklist": [{"title": "Storefront UI", "description": "Catalog + cart", "category": "Core"}],
            },
        },
    )
    assert (await client.post(f"/api/projects/{pid}/brief/share-scope", headers=f1_hdrs)).status_code == 200
    assert (
        await client.post(
            f"/api/projects/{pid}/brief/decide-initial-scope",
            headers=c1_hdrs,
            json={"decision": "approved", "comments": "Confirmed v1.0"},
        )
    ).status_code == 200

    return pid, f1_hdrs, f2_hdrs, c1_hdrs


@pytest.mark.asyncio
async def test_feature_analysis_formula_and_configurable_hourly_rate(client: AsyncClient):
    pid, f1_hdrs, f2_hdrs, c1_hdrs = await _setup_project(client, budget=16000)

    # 1. Without a configured hourly rate -> no market rate invented!
    no_rate_res = await client.post(
        f"/api/projects/{pid}/proposals/analyze-feature",
        headers=f1_hdrs,
        json={
            "title": "Wishlist",
            "description": "Allow shoppers to save favorite products to a wishlist page.",
        },
    )
    assert no_rate_res.status_code == 200
    no_rate = no_rate_res.json()
    assert no_rate["hourly_rate_configured"] is False
    assert no_rate["hourly_rate"] is None
    assert no_rate["additional_feature_cost"] == 0.0
    assert no_rate["estimated_development_hours"] == 7.0
    assert no_rate["work_breakdown"] == {
        "frontend_hours": 3.0,
        "backend_hours": 2.0,
        "database_hours": 1.0,
        "integration_hours": 0.0,
        "testing_hours": 1.0,
    }

    # 2. Configure hourly_rate = 500 & daily_working_hours = 6 and save to profile
    wishlist_res = await client.post(
        f"/api/projects/{pid}/proposals/analyze-feature",
        headers=f1_hdrs,
        json={
            "title": "Wishlist",
            "description": "Allow shoppers to save favorite products to a wishlist page.",
            "hourly_rate": 500,
            "daily_working_hours": 6,
            "save_rate_to_profile": True,
        },
    )
    assert wishlist_res.status_code == 200
    w = wishlist_res.json()
    assert w["hourly_rate_configured"] is True
    assert w["hourly_rate"] == 500.0
    assert w["estimated_development_hours"] == 7.0
    assert w["additional_feature_cost"] == 3500.0  # 7 * 500
    assert w["additional_working_days"] == pytest.approx(7.0 / 6.0, abs=0.01)

    # Verify saved on freelancer profile and reused automatically when hourly_rate omitted
    me = (await client.get("/api/auth/me", headers=f1_hdrs)).json()
    assert me["hourly_rate"] == 500.0
    assert me["daily_working_hours"] == 6.0

    reviews_res = await client.post(
        f"/api/projects/{pid}/proposals/analyze-feature",
        headers=f1_hdrs,
        json={
            "title": "Product Reviews",
            "description": "Allow customers to submit star ratings and product reviews.",
        },
    )
    assert reviews_res.status_code == 200
    rv = reviews_res.json()
    assert rv["hourly_rate"] == 500.0
    assert rv["estimated_development_hours"] == 5.0
    assert rv["additional_feature_cost"] == 2500.0  # 5 * 500
    assert rv["additional_working_days"] == pytest.approx(5.0 / 6.0, abs=0.01)

    # RBAC: client and unassigned freelancer blocked
    assert (
        await client.post(
            f"/api/projects/{pid}/proposals/analyze-feature",
            headers=c1_hdrs,
            json={"title": "Wishlist", "description": "Save items"},
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/projects/{pid}/proposals/analyze-feature",
            headers=f2_hdrs,
            json={"title": "Wishlist", "description": "Save items"},
        )
    ).status_code == 403


@pytest.mark.asyncio
async def test_partial_and_full_proposal_approval_budget_updates(client: AsyncClient):
    pid, f1_hdrs, _, c1_hdrs = await _setup_project(client, budget=20000)

    # Create Wishlist proposal (7h * 500 = 3500) & Product Reviews proposal (5h * 500 = 2500)
    p_wishlist = (
        await client.post(
            f"/api/projects/{pid}/proposals",
            headers=f1_hdrs,
            json={
                "title": "Wishlist",
                "description": "Allow users to save favorite products.",
                "reason": "Boost repeat customer visits",
                "client_benefits": "Shoppers can bookmark items easily",
                "work_breakdown": {
                    "frontend_hours": 3,
                    "backend_hours": 2,
                    "database_hours": 1,
                    "integration_hours": 0,
                    "testing_hours": 1,
                },
                "hourly_rate": 500,
                "daily_working_hours": 6,
                "auto_calculate_from_hours": True,
                "ai_estimation_explanation": "FE 3h + BE 2h + DB 1h + Testing 1h = 7h × ₹500 = ₹3,500",
                "additional_deliverables": [{"title": "Wishlist Feature", "description": "Save/remove API + UI"}],
                "submit_immediately": True,
            },
        )
    ).json()
    assert p_wishlist["estimated_development_hours"] == 7.0
    assert p_wishlist["estimated_cost"] == 3500.0
    assert p_wishlist["original_project_budget"] == 20000.0
    assert p_wishlist["updated_project_budget"] is None

    p_reviews = (
        await client.post(
            f"/api/projects/{pid}/proposals",
            headers=f1_hdrs,
            json={
                "title": "Product Reviews",
                "description": "Star ratings and written customer reviews.",
                "reason": "Social proof for buyers",
                "client_benefits": "Higher product conversion",
                "work_breakdown": {
                    "frontend_hours": 2,
                    "backend_hours": 1.5,
                    "database_hours": 0.5,
                    "integration_hours": 0,
                    "testing_hours": 1,
                },
                "hourly_rate": 500,
                "daily_working_hours": 6,
                "auto_calculate_from_hours": True,
                "additional_deliverables": [{"title": "Reviews & Ratings", "description": "Review form & ratings UI"}],
                "submit_immediately": True,
            },
        )
    ).json()
    assert p_reviews["estimated_development_hours"] == 5.0
    assert p_reviews["estimated_cost"] == 2500.0

    # Pending proposals must NOT alter official project budget
    proj_pending = (await client.get(f"/api/projects/{pid}", headers=c1_hdrs)).json()
    assert proj_pending["budget"] == 20000.0
    assert proj_pending["original_budget"] == 20000.0

    # Freelancer cannot approve own proposal
    assert (
        await client.post(
            f"/api/projects/{pid}/proposals/{p_wishlist['id']}/decide",
            headers=f1_hdrs,
            json={"decision": "approved"},
        )
    ).status_code == 403

    # Approve ONLY Wishlist -> Budget = 20,000 + 3,500 = 23,500
    app_w = await client.post(
        f"/api/projects/{pid}/proposals/{p_wishlist['id']}/decide",
        headers=c1_hdrs,
        json={"decision": "approved", "comments": "Approve Wishlist"},
    )
    assert app_w.status_code == 200
    assert app_w.json()["updated_project_budget"] == 23500.0
    assert app_w.json()["original_project_budget"] == 20000.0
    assert app_w.json()["decided_at"] is not None

    proj_after_w = (await client.get(f"/api/projects/{pid}", headers=c1_hdrs)).json()
    assert proj_after_w["budget"] == 23500.0
    assert proj_after_w["original_budget"] == 20000.0

    # Duplicate approval blocked -> no double update
    dup_w = await client.post(
        f"/api/projects/{pid}/proposals/{p_wishlist['id']}/decide",
        headers=c1_hdrs,
        json={"decision": "approved"},
    )
    assert dup_w.status_code in (400, 409)
    assert (await client.get(f"/api/projects/{pid}", headers=c1_hdrs)).json()["budget"] == 23500.0

    # Reject Product Reviews -> Budget MUST stay 23,500
    rej_r = await client.post(
        f"/api/projects/{pid}/proposals/{p_reviews['id']}/decide",
        headers=c1_hdrs,
        json={"decision": "rejected", "comments": "Skip reviews for now"},
    )
    assert rej_r.status_code == 200
    assert rej_r.json()["status"] == "rejected"
    assert rej_r.json()["updated_project_budget"] is None
    assert (await client.get(f"/api/projects/{pid}", headers=c1_hdrs)).json()["budget"] == 23500.0

    # Now create and approve a second Product Reviews proposal -> Budget = 20,000 + 3,500 + 2,500 = 26,000
    p_reviews2 = (
        await client.post(
            f"/api/projects/{pid}/proposals",
            headers=f1_hdrs,
            json={
                "title": "Product Reviews v2",
                "description": "Star ratings and customer reviews.",
                "reason": "Client reconsidered",
                "client_benefits": "Builds buyer trust",
                "work_breakdown": {
                    "frontend_hours": 2,
                    "backend_hours": 1.5,
                    "database_hours": 0.5,
                    "integration_hours": 0,
                    "testing_hours": 1,
                },
                "hourly_rate": 500,
                "auto_calculate_from_hours": True,
                "submit_immediately": True,
            },
        )
    ).json()
    app_r2 = await client.post(
        f"/api/projects/{pid}/proposals/{p_reviews2['id']}/decide",
        headers=c1_hdrs,
        json={"decision": "approved", "comments": "Approve reviews too"},
    )
    assert app_r2.status_code == 200
    assert app_r2.json()["updated_project_budget"] == 26000.0

    proj_final = (await client.get(f"/api/projects/{pid}", headers=c1_hdrs)).json()
    assert proj_final["budget"] == 26000.0
    assert proj_final["original_budget"] == 20000.0
