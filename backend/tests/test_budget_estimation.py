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


async def _register_users(client: AsyncClient):
    res_f = await client.post(
        "/api/auth/register",
        json={
            "name": "Senior Freelancer",
            "email": "senior.dev@test.com",
            "password": "Password123!",
            "role": "freelancer",
            "title": "Full Stack Engineer",
            "skills": ["React", "FastAPI", "MongoDB", "Stripe", "Python"],
            "experience_years": 6,
        },
    )
    assert res_f.status_code == 201
    f_token = res_f.json()["access_token"]

    res_c = await client.post(
        "/api/auth/register",
        json={
            "name": "Client Owner",
            "email": "client.owner@test.com",
            "password": "Password123!",
            "role": "client",
            "company": "Test Co",
        },
    )
    assert res_c.status_code == 201
    c_token = res_c.json()["access_token"]
    return {"Authorization": f"Bearer {f_token}"}, {"Authorization": f"Bearer {c_token}"}


async def _create_project_with_brief(
    client: AsyncClient,
    f_hdrs: dict,
    *,
    name: str,
    description: str,
    budget: float,
    duration_days: int,
    confirmed_requirements: list[str],
    deliverables_checklist: list[dict],
    unclear_requirements: list[str] = None,
    missing_information: list[str] = None,
    skills: list[str] = None,
):
    proj_res = await client.post(
        "/api/projects",
        headers=f_hdrs,
        json={
            "name": name,
            "client_name": "Client Owner",
            "client_email": "client.owner@test.com",
            "description": description,
            "required_skills": skills or ["React", "FastAPI", "MongoDB"],
            "currency": "₹",
            "budget": budget,
            "duration_days": duration_days,
        },
    )
    assert proj_res.status_code == 201
    pid = proj_res.json()["id"]

    brief_res = await client.put(
        f"/api/projects/{pid}/brief",
        headers=f_hdrs,
        json={
            "raw_client_request": description,
            "ai_mode": "rule_based",
            "ai_model": "briefready-nlp-v1",
            "brief": {
                "project_overview": description,
                "confirmed_requirements": confirmed_requirements,
                "unclear_requirements": unclear_requirements or [],
                "missing_information": missing_information or [],
                "deliverables_checklist": deliverables_checklist,
            },
        },
    )
    assert brief_res.status_code == 200
    return pid


@pytest.mark.asyncio
async def test_independent_budget_math_complexity_and_configurable_rate(client: AsyncClient):
    f_hdrs, _ = await _register_users(client)

    simple_pid = await _create_project_with_brief(
        client,
        f_hdrs,
        name="Bakery Landing Page",
        description="Build a 3-page static showcase website with hero banner and about page.",
        budget=150000,
        duration_days=20,
        confirmed_requirements=[
            "Responsive home landing page with hero banner and brand story",
            "About page with static bakery gallery and hours",
        ],
        deliverables_checklist=[
            {"title": "Home Landing Page UI", "description": "Hero and brand showcase", "category": "Frontend"},
            {"title": "About Page UI", "description": "Gallery and hours", "category": "Frontend"},
        ],
        skills=["React", "Tailwind CSS"],
    )

    complex_pid = await _create_project_with_brief(
        client,
        f_hdrs,
        name="AI Multi-Tenant SaaS + Payments",
        description="Build a multi-tenant SaaS with JWT RBAC auth, Stripe payment gateway webhooks, AI chatbot analytics dashboard, and audit trail.",
        budget=50000,
        duration_days=4,
        confirmed_requirements=[
            "Multi-tenant RBAC authentication with JWT and 2FA",
            "Stripe subscription payment gateway with billing webhooks",
            "AI LLM chatbot analytics dashboard with charts and audit trail",
            "Automated email notification workflows and MongoDB schema",
        ],
        deliverables_checklist=[
            {"title": "Auth & RBAC Security Module", "description": "JWT + 2FA login", "category": "Backend"},
            {"title": "Stripe Billing & Webhooks", "description": "Subscription payments", "category": "Integration"},
            {"title": "AI Analytics Dashboard", "description": "Real-time charts & LLM chat", "category": "Full Stack"},
        ],
        skills=["React", "FastAPI", "MongoDB", "Stripe", "Python"],
    )

    est_simple_res = await client.post(f"/api/projects/{simple_pid}/budget-estimate", headers=f_hdrs, json={})
    est_complex_res = await client.post(f"/api/projects/{complex_pid}/budget-estimate", headers=f_hdrs, json={})
    assert est_simple_res.status_code == 200
    assert est_complex_res.status_code == 200

    est_simple = est_simple_res.json()
    est_complex = est_complex_res.json()

    # Complexity and effort scale independently from client budget (simple had 150k budget, complex had 50k!)
    assert est_simple["parameter_analysis"]["project_complexity"] == "Simple"
    assert est_complex["parameter_analysis"]["project_complexity"] == "Complex"
    assert est_complex["parameter_analysis"]["estimated_development_hours"] > est_simple["parameter_analysis"]["estimated_development_hours"]
    assert est_complex["cost_breakdown"]["recommended_budget"] > est_simple["cost_breakdown"]["recommended_budget"]

    # Simple had excessive 150k budget -> higher than estimated requirement
    assert est_simple["client_budget_comparison"]["status"] == "Budget is higher than the estimated requirement."
    # Complex had tight 50k budget and 4 days -> insufficient & unrealistic deadline
    assert est_complex["client_budget_comparison"]["status"] == "Budget may be insufficient."
    assert est_complex["timeline_estimate"]["is_deadline_realistic"] is False
    assert est_complex["timeline_estimate"]["additional_days_needed"] > 0

    # Verify exact math invariants on complex estimate
    cb = est_complex["cost_breakdown"]
    hours = est_complex["parameter_analysis"]["estimated_development_hours"]
    rate = est_complex["hourly_rate_assumption"]["rate"]
    assert est_complex["hourly_rate_assumption"]["is_editable_assumption"] is True
    assert cb["base_development_cost"] == pytest.approx(round(hours * rate, 2), abs=0.05)
    assert cb["recommended_budget"] == pytest.approx(
        round(cb["base_development_cost"] + cb["additional_costs"] + cb["contingency_cost"], 2),
        abs=0.05,
    )
    assert cb["estimated_min_budget"] <= cb["recommended_budget"] <= cb["estimated_max_budget"]

    # Recalculate with custom hourly rate = 2000 & hourly pricing model -> check diff & history
    recalc_res = await client.post(
        f"/api/projects/{complex_pid}/budget-estimate",
        headers=f_hdrs,
        json={"hourly_rate": 2000, "pricing_model": "hourly", "contingency_percent": 10},
    )
    assert recalc_res.status_code == 200
    recalc = recalc_res.json()
    assert recalc["hourly_rate_assumption"]["is_editable_assumption"] is False
    assert recalc["hourly_rate_assumption"]["rate"] == 2000.0
    assert recalc["change_from_previous"] is not None
    assert recalc["change_from_previous"]["recommended_budget_delta"] > 0

    # Verify client DB budget was NEVER mutated
    proj_after = await client.get(f"/api/projects/{complex_pid}", headers=f_hdrs)
    assert proj_after.json()["budget"] == 50000.0

    # History has 2 entries
    hist_res = await client.get(f"/api/projects/{complex_pid}/budget-estimate/history", headers=f_hdrs)
    assert hist_res.status_code == 200
    assert len(hist_res.json()) == 2


@pytest.mark.asyncio
async def test_client_budget_sufficient_and_missing_info_and_unapproved_proposal_isolation(client: AsyncClient):
    f_hdrs, c_hdrs = await _register_users(client)

    # 1. Missing info / budget cannot be evaluated
    missing_pid = await _create_project_with_brief(
        client,
        f_hdrs,
        name="Vague E-Commerce Store",
        description="Build an online store.",
        budget=0,
        duration_days=14,
        confirmed_requirements=["Online storefront landing page"],
        deliverables_checklist=[],
        missing_information=[
            "Payment gateway provider not selected",
            "Catalog size and product variants unknown",
            "Shipping rates and tax rules missing",
            "Hosting and domain setup unclear",
        ],
    )
    miss_est = (await client.post(f"/api/projects/{missing_pid}/budget-estimate", headers=f_hdrs, json={})).json()
    assert miss_est["client_budget_comparison"]["status"] == "Budget cannot be evaluated because information is missing."
    assert len(miss_est["missing_or_unclear_items"]) >= 3
    assert len(miss_est["potential_additional_costs"]) >= 3

    # 2. Project with confirmed scope where budget is sufficient + unapproved proposal isolation
    ecom_pid = await _create_project_with_brief(
        client,
        f_hdrs,
        name="Skincare Storefront",
        description="E-commerce product catalog, shopping cart, and contact form.",
        budget=80000,
        duration_days=25,
        confirmed_requirements=[
            "Responsive skincare product catalog with category filter",
            "Shopping cart and checkout order form",
            "Contact inquiry form with email confirmation",
        ],
        deliverables_checklist=[
            {"title": "Skincare Product Catalog UI", "description": "Catalog with category filters", "category": "Frontend"},
            {"title": "Shopping Cart & Checkout", "description": "Cart state and order form", "category": "Full Stack"},
        ],
        missing_information=["Payment gateway provider not selected"],
    )

    first_est = (await client.post(f"/api/projects/{ecom_pid}/budget-estimate", headers=f_hdrs, json={"hourly_rate": 1000})).json()
    rec_val = first_est["cost_breakdown"]["recommended_budget"]

    # Adjust project budget to exact recommended_budget and check "Budget is sufficient."
    await client.put(f"/api/projects/{ecom_pid}", headers=f_hdrs, json={"budget": rec_val})
    suff_est = (await client.post(f"/api/projects/{ecom_pid}/budget-estimate", headers=f_hdrs, json={"hourly_rate": 1000})).json()
    assert suff_est["client_budget_comparison"]["status"] == "Budget is sufficient."

    # Add an UNAPPROVED feature proposal -> MUST NOT change effort hours or cost!
    prop_res = await client.post(
        f"/api/projects/{ecom_pid}/proposals",
        headers=f_hdrs,
        json={
            "title": "Loyalty Points & Wallet Engine",
            "description": "Full wallet ledger, reward points accrual, and redemption flow.",
            "reason": "Retention",
            "client_benefits": "Repeat purchases",
            "estimated_days": 8,
            "estimated_cost": 45000,
            "additional_deliverables": [{"title": "Loyalty Wallet Module", "description": "Points wallet"}],
            "submit_immediately": True,
        },
    )
    assert prop_res.status_code == 201
    prop_id = prop_res.json()["id"]

    with_pending = (await client.post(f"/api/projects/{ecom_pid}/budget-estimate", headers=f_hdrs, json={"hourly_rate": 1000})).json()
    assert with_pending["excluded_unapproved_proposals_count"] == 1
    assert with_pending["parameter_analysis"]["estimated_development_hours"] == suff_est["parameter_analysis"]["estimated_development_hours"]
    assert with_pending["cost_breakdown"]["recommended_budget"] == suff_est["cost_breakdown"]["recommended_budget"]

    # Confirm Initial Scope (Version 1) so the client can approve additional feature proposals
    share_res = await client.post(f"/api/projects/{ecom_pid}/brief/share-scope", headers=f_hdrs)
    assert share_res.status_code == 200
    init_dec_res = await client.post(
        f"/api/projects/{ecom_pid}/brief/decide-initial-scope",
        headers=c_hdrs,
        json={"decision": "approved", "comments": "Initial scope confirmed"},
    )
    assert init_dec_res.status_code == 200

    # Now client answers a clarification resolving payment gateway AND approves the proposal -> dynamic recalculation increases scope & clears missing item!
    q_res = await client.post(
        f"/api/projects/{ecom_pid}/clarifications",
        headers=f_hdrs,
        json={"questions": [{"question": "Which payment gateway should we integrate?", "context": "Checkout"}]},
    )
    cid = q_res.json()[0]["id"]
    ans_res = await client.post(
        f"/api/projects/{ecom_pid}/clarifications/{cid}/answer",
        headers=c_hdrs,
        json={"answer": "Use Razorpay payment gateway with UPI and card support."},
    )
    assert ans_res.status_code == 200
    dec_res = await client.post(
        f"/api/projects/{ecom_pid}/proposals/{prop_id}/decide",
        headers=c_hdrs,
        json={"decision": "approved", "comments": "Approved loyalty wallet"},
    )
    assert dec_res.status_code == 200

    after_approval = (await client.post(f"/api/projects/{ecom_pid}/budget-estimate", headers=f_hdrs, json={"hourly_rate": 1000})).json()
    assert after_approval["excluded_unapproved_proposals_count"] == 0
    assert after_approval["parameter_analysis"]["estimated_development_hours"] > with_pending["parameter_analysis"]["estimated_development_hours"]
    assert after_approval["cost_breakdown"]["recommended_budget"] > with_pending["cost_breakdown"]["recommended_budget"]
    assert after_approval["change_from_previous"]["recommended_budget_delta"] > 0
    # Payment gateway missing item should be resolved by Razorpay answer
    assert not any("payment gateway" in m.lower() for m in after_approval["missing_or_unclear_items"])

    # Client cannot trigger POST /budget-estimate (freelancer-only), but CAN read GET /budget-estimate
    client_post = await client.post(f"/api/projects/{ecom_pid}/budget-estimate", headers=c_hdrs, json={})
    assert client_post.status_code == 403
    client_get = await client.get(f"/api/projects/{ecom_pid}/budget-estimate", headers=c_hdrs)
    assert client_get.status_code == 200


@pytest.mark.asyncio
async def test_ai_suggestions_are_effort_based_and_ignore_client_budget(client: AsyncClient):
    f_hdrs, _ = await _register_users(client)

    pid_low = await _create_project_with_brief(
        client,
        f_hdrs,
        name="Store Low Budget",
        description="Simple online catalog site.",
        budget=5000,
        duration_days=15,
        confirmed_requirements=["Product catalog"],
        deliverables_checklist=[{"title": "Catalog", "description": "Catalog UI", "category": "Frontend"}],
    )
    pid_high = await _create_project_with_brief(
        client,
        f_hdrs,
        name="Store High Budget",
        description="Simple online catalog site.",
        budget=500000,
        duration_days=15,
        confirmed_requirements=["Product catalog"],
        deliverables_checklist=[{"title": "Catalog", "description": "Catalog UI", "category": "Frontend"}],
    )

    sug_low = (await client.post(f"/api/projects/{pid_low}/brief/suggestions", headers=f_hdrs)).json()
    sug_high = (await client.post(f"/api/projects/{pid_high}/brief/suggestions", headers=f_hdrs)).json()

    assert len(sug_low["suggestions"]) > 0
    assert sug_low["suggestions"][0]["estimated_cost"] == sug_high["suggestions"][0]["estimated_cost"]
