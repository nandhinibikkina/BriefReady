import base64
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
        "deliverables",
        "feature_proposals",
        "scope_versions",
        "notifications",
        "activity_logs",
    ]:
        await db[col].delete_many({})

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    await close_mongo_connection()


@pytest.mark.asyncio
async def test_real_client_freelancer_end_to_end_workflow(client: AsyncClient):
    # 0. Health check
    health = await client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["database"] == "connected"

    # 1. Register two Clients and two Freelancers
    c1 = await client.post(
        "/api/auth/register",
        json={
            "name": "Client Alpha",
            "email": "alpha@client.com",
            "password": "Password123!",
            "role": "client",
            "company": "Alpha Commerce",
        },
    )
    assert c1.status_code == 201
    c1_headers = {"Authorization": f"Bearer {c1.json()['access_token']}"}

    c2 = await client.post(
        "/api/auth/register",
        json={
            "name": "Client Beta",
            "email": "beta@client.com",
            "password": "Password123!",
            "role": "client",
            "company": "Beta Labs",
        },
    )
    assert c2.status_code == 201
    c2_headers = {"Authorization": f"Bearer {c2.json()['access_token']}"}

    f1 = await client.post(
        "/api/auth/register",
        json={
            "name": "Freelancer Maya",
            "email": "maya@dev.com",
            "password": "Password123!",
            "role": "FREELANCER",
            "title": "Full-Stack React & Python Engineer",
            "skills": ["React", "FastAPI", "MongoDB", "Tailwind CSS"],
            "experience": "5 years building SaaS and e-commerce platforms",
            "experience_years": 5,
            "portfolio_url": "https://maya.dev",
            "availability": "available",
        },
    )
    assert f1.status_code == 201
    f1_id = f1.json()["user"]["id"]
    f1_headers = {"Authorization": f"Bearer {f1.json()['access_token']}"}

    f2 = await client.post(
        "/api/auth/register",
        json={
            "name": "Freelancer Liam",
            "email": "liam@dev.com",
            "password": "Password123!",
            "role": "freelancer",
            "title": "Mobile Flutter Developer",
            "skills": ["Flutter", "Dart", "Firebase"],
            "experience": "2 years mobile apps",
            "experience_years": 2,
            "portfolio_url": "https://liam.dev",
            "availability": "part_time",
        },
    )
    assert f2.status_code == 201
    f2_headers = {"Authorization": f"Bearer {f2.json()['access_token']}"}

    # 2. Client Alpha browses real freelancer directory & filters
    react_fl = (await client.get("/api/freelancers?skill=React&min_experience=4", headers=c1_headers)).json()
    assert len(react_fl) == 1
    assert react_fl[0]["id"] == f1_id

    # 3. Client Alpha sends Section 9 Test Case Request:
    #    Project: E-Commerce Website Development | Budget: ₹16,000 | Deadline: 2026-12-28
    #    Includes 'orders 5' to verify 'Rs. 5' regex false-positive never occurs!
    att_b64 = base64.b64encode(b"Wireframe notes v1").decode("utf-8")
    req_res = await client.post(
        "/api/project-requests",
        headers=c1_headers,
        json={
            "freelancer_id": f1_id,
            "project_title": "E-Commerce Website Development",
            "project_description": "I need an e-commerce website with a home page, about page, contact page, product display, and a simple shopping cart. It should work on mobile and handle orders 5 days a week.",
            "detailed_requirements": "Storefront pages, product display, simple shopping cart, responsive mobile layout.",
            "required_skills": ["React", "FastAPI"],
            "expected_deliverables": ["Home & About Pages", "Product Display", "Shopping Cart"],
            "currency": "₹",
            "budget": 16000,
            "expected_deadline": "2026-12-28",
            "attachments": [
                {
                    "filename": "notes.txt",
                    "content_type": "text/plain",
                    "size_bytes": 18,
                    "data_base64": att_b64,
                }
            ],
        },
    )
    assert req_res.status_code == 201
    req_id = req_res.json()["id"]

    # Request isolation & rejection test
    assert len((await client.get("/api/project-requests", headers=f2_headers)).json()) == 0
    assert (await client.post(f"/api/project-requests/{req_id}/accept", headers=f2_headers)).status_code == 403

    req2 = (
        await client.post(
            "/api/project-requests",
            headers=c2_headers,
            json={
                "freelancer_id": f1_id,
                "project_title": "Beta Quick App",
                "project_description": "Need a quick prototype app built in 2 days.",
                "detailed_requirements": "Prototype screen only.",
                "budget": 2000,
                "expected_deadline": "2027-01-10",
            },
        )
    ).json()
    rej_req = await client.post(
        f"/api/project-requests/{req2['id']}/reject",
        headers=f1_headers,
        json={"rejection_reason": "Timeline too tight"},
    )
    assert rej_req.status_code == 200
    assert len((await client.get("/api/projects", headers=c2_headers)).json()) == 0

    # 4. Freelancer Maya accepts -> assigned project with ₹16,000 & 2026-12-28
    acc_res = await client.post(f"/api/project-requests/{req_id}/accept", headers=f1_headers)
    assert acc_res.status_code == 200
    pid = acc_res.json()["project"]["id"]
    assert acc_res.json()["project"]["budget"] == 16000
    assert acc_res.json()["project"]["deadline"] == "2026-12-28"

    # Privacy checks
    assert (await client.get(f"/api/projects/{pid}", headers=c2_headers)).status_code == 403
    assert (await client.get(f"/api/projects/{pid}", headers=f2_headers)).status_code == 403

    # 5. AI Brief Generation -> verify ₹16,000 (NOT Rs. 5), Missing Info, Unclear, Quotes, Unconfirmed Assumptions
    src = (await client.get(f"/api/projects/{pid}/source-request", headers=f1_headers)).json()
    assert "Budget:" not in src["formatted_text"]  # No synthetic budget line injected into quotes

    gen_res = await client.post(
        f"/api/projects/{pid}/brief/generate",
        headers=f1_headers,
        json={"raw_client_request": src["formatted_text"]},
    )
    assert gen_res.status_code == 200
    brief = gen_res.json()["brief"]

    # Budget & timeline must come from DB accurately
    assert brief["extracted_metadata"]["mentioned_budget"] == "₹16,000"
    assert "2026-12-28" in brief["extracted_metadata"]["mentioned_timeline"]

    # Exact quotes preserved verbatim
    for quote in brief["original_client_quotes"]:
        assert quote in src["formatted_text"]

    # Missing Info must detect all 9 genuine e-commerce gaps
    missing_joined = " ".join(brief["missing_information"]).lower()
    for expected_missing in [
        "payment gateway",
        "shipping",
        "return",
        "product quantity",
        "hosting",
        "security",
        "performance",
        "email notification",
        "admin permissions",
    ]:
        assert expected_missing in missing_joined

    # Assumptions must be marked [UNCONFIRMED] and NOT placed in confirmed_requirements
    assert len(brief["suggested_assumptions"]) >= 3
    for a in brief["suggested_assumptions"]:
        assert "[UNCONFIRMED]" in a
        assert a not in brief["confirmed_requirements"]

    # 6. Save brief -> must NOT create Version 1 yet!
    save_brief = await client.put(
        f"/api/projects/{pid}/brief",
        headers=f1_headers,
        json={
            "raw_client_request": src["formatted_text"],
            "ai_mode": gen_res.json()["ai_mode"],
            "ai_model": gen_res.json()["ai_model"],
            "brief": brief,
        },
    )
    assert save_brief.status_code == 200
    assert (await client.get(f"/api/projects/{pid}", headers=f1_headers)).json()["current_version"] == 0
    assert len((await client.get(f"/api/projects/{pid}/versions", headers=f1_headers)).json()) == 0

    # 7. Deliverables status tracking (pending -> in_progress -> completed) & editing
    delivs = (await client.get(f"/api/projects/{pid}/deliverables", headers=f1_headers)).json()
    d0 = delivs[0]
    assert d0["status"] == "pending"
    d_inprog = (
        await client.patch(
            f"/api/projects/{pid}/deliverables/{d0['id']}",
            headers=f1_headers,
            json={"status": "in_progress", "title": d0["title"] + " (Updated)"},
        )
    ).json()
    assert d_inprog["status"] == "in_progress"
    assert d_inprog["is_completed"] is False

    d_done = (
        await client.patch(
            f"/api/projects/{pid}/deliverables/{d0['id']}",
            headers=f1_headers,
            json={"status": "completed"},
        )
    ).json()
    assert d_done["status"] == "completed"
    assert d_done["is_completed"] is True

    # 8. Clarifications: Unauthorized client & unassigned freelancer blocked; assigned freelancer succeeds
    assert (
        await client.post(
            f"/api/projects/{pid}/clarifications",
            headers=c1_headers,
            json={"questions": [{"question": "Blocked client question?"}]},
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/projects/{pid}/clarifications",
            headers=f2_headers,
            json={"questions": [{"question": "Blocked unassigned freelancer question?"}]},
        )
    ).status_code == 403

    clar_create = await client.post(
        f"/api/projects/{pid}/clarifications",
        headers=f1_headers,
        json={"questions": [{"question": "Which payment gateway should we integrate?", "context": "Checkout"}]},
    )
    assert clar_create.status_code == 201
    qid = clar_create.json()[0]["id"]

    req_clar = await client.post(
        f"/api/projects/{pid}/clarifications/{qid}/request-clarification",
        headers=c1_headers,
        json={"message": "What options do you support in India?"},
    )
    assert req_clar.status_code == 200
    assert req_clar.json()["status"] == "needs_freelancer_clarification"

    follow_up = await client.post(
        f"/api/projects/{pid}/clarifications/{qid}/follow-up",
        headers=f1_headers,
        json={"message": "We can integrate Razorpay, Cashfree, or Stripe."},
    )
    assert follow_up.status_code == 200
    assert follow_up.json()["status"] == "pending"

    clar_ans = await client.post(
        f"/api/projects/{pid}/clarifications/{qid}/answer",
        headers=c1_headers,
        json={"answer": "Use Razorpay for UPI and cards."},
    )
    assert clar_ans.status_code == 200
    assert clar_ans.json()["status"] == "answered"

    clar_apply = await client.post(
        f"/api/projects/{pid}/clarifications/{qid}/apply",
        headers=f1_headers,
        json={"clarified_requirement": "Razorpay payment gateway integration for UPI and cards."},
    )
    assert clar_apply.status_code == 200
    assert clar_apply.json()["status"] == "applied_to_brief"

    # 9. Initial Scope Approval creates Version 1 (and feature approval before Version 1 is blocked)
    prop_res = await client.post(
        f"/api/projects/{pid}/proposals",
        headers=f1_headers,
        json={
            "title": "AI Chatbot Assistant",
            "description": "Add interactive shopping assistant widget",
            "reason": "Helps shoppers find products 24/7",
            "client_benefits": "Faster support and higher conversions",
            "estimated_days": 3,
            "estimated_cost": 2000,
            "additional_deliverables": [
                {"title": "Chatbot UI", "description": "Floating chat widget"},
                {"title": "Chatbot Integration", "description": "Catalog FAQ endpoint"},
            ],
            "submit_immediately": True,
        },
    )
    assert prop_res.status_code == 201
    prop = prop_res.json()

    # Proposed deliverables must appear in /deliverables/proposed, NOT /deliverables
    proposed_list = (await client.get(f"/api/projects/{pid}/deliverables/proposed", headers=f1_headers)).json()
    assert any(x["title"] == "Chatbot UI" for x in proposed_list)
    confirmed_titles = [d["title"] for d in (await client.get(f"/api/projects/{pid}/deliverables", headers=f1_headers)).json()]
    assert "Chatbot UI" not in confirmed_titles

    # Cannot approve feature proposal before Initial Scope (Version 1) is confirmed
    premature_app = await client.post(
        f"/api/projects/{pid}/proposals/{prop['id']}/decide",
        headers=c1_headers,
        json={"decision": "approved", "comments": "Too early"},
    )
    assert premature_app.status_code == 400

    # Share & Client approves Initial Scope -> Version 1 created!
    assert (await client.post(f"/api/projects/{pid}/brief/share-scope", headers=f1_headers)).status_code == 200
    agree_res = await client.post(
        f"/api/projects/{pid}/brief/decide-initial-scope",
        headers=c1_headers,
        json={"decision": "approved", "comments": "Confirmed Version 1 scope"},
    )
    assert agree_res.status_code == 200
    assert agree_res.json()["current_version"] == 1

    versions_v1 = (await client.get(f"/api/projects/{pid}/versions", headers=c1_headers)).json()
    assert len(versions_v1) == 1
    assert versions_v1[0]["version_label"] == "Version 1"

    # 10. Now Client approves AI Chatbot (+2000) and another proposal (+2420) -> budget ₹16,000 -> ₹20,420
    prop2 = (
        await client.post(
            f"/api/projects/{pid}/proposals",
            headers=f1_headers,
            json={
                "title": "Security & Search Upgrade",
                "description": "Add security hardening and smart search",
                "reason": "Protect forms and improve product discovery",
                "client_benefits": "Safer store and faster search",
                "estimated_days": 2,
                "estimated_cost": 2420,
                "additional_deliverables": [{"title": "Search & Rate Limiter", "description": "Filter bar & middleware"}],
                "submit_immediately": True,
            },
        )
    ).json()

    # Pending proposal must NOT change official budget yet
    assert (await client.get(f"/api/dashboard/stats", headers=c1_headers)).json()["recent_projects"][0]["budget"] == 16000
    assert (await client.get(f"/api/dashboard/stats", headers=f1_headers)).json()["recent_projects"][0]["budget"] == 16000

    app_res = await client.post(
        f"/api/projects/{pid}/proposals/{prop['id']}/decide",
        headers=c1_headers,
        json={"decision": "approved", "comments": "Approved!"},
    )
    assert app_res.status_code == 200

    # Duplicate approval must fail and NOT double-count budget
    dup_res = await client.post(
        f"/api/projects/{pid}/proposals/{prop['id']}/decide",
        headers=c1_headers,
        json={"decision": "approved", "comments": "Duplicate click"},
    )
    assert dup_res.status_code in (400, 409)

    app_res2 = await client.post(
        f"/api/projects/{pid}/proposals/{prop2['id']}/decide",
        headers=c1_headers,
        json={"decision": "approved", "comments": "Approved second addition!"},
    )
    assert app_res2.status_code == 200

    # Both Client and Freelancer dashboards & projects must display ₹20,420 identically
    c1_dash_final = (await client.get("/api/dashboard/stats", headers=c1_headers)).json()
    f1_dash_final = (await client.get("/api/dashboard/stats", headers=f1_headers)).json()
    assert c1_dash_final["recent_projects"][0]["budget"] == 20420
    assert f1_dash_final["recent_projects"][0]["budget"] == 20420
    assert c1_dash_final["recent_requests"][0]["current_project_budget"] == 20420
    f1_accepted_req = next(r for r in f1_dash_final["recent_requests"] if r.get("project_id") == pid)
    assert f1_accepted_req["current_project_budget"] == 20420

    proj_final = (await client.get(f"/api/projects/{pid}", headers=c1_headers)).json()
    assert proj_final["budget"] == 20420
    assert proj_final["original_budget"] == 16000
    assert proj_final["current_version"] == 3

    versions_v3 = (await client.get(f"/api/projects/{pid}/versions", headers=c1_headers)).json()
    assert len(versions_v3) == 3
    assert [v["version_label"] for v in versions_v3] == ["Version 1", "Version 2", "Version 3"]

    # Chatbot UI and Search & Rate Limiter appear in confirmed deliverables
    confirmed_after = [d["title"] for d in (await client.get(f"/api/projects/{pid}/deliverables", headers=f1_headers)).json()]
    assert "Chatbot UI" in confirmed_after
    assert "Search & Rate Limiter" in confirmed_after
