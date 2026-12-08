import os
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ["MONGODB_URI"] = "mongodb://127.0.0.1:27017"
os.environ["MONGODB_DB_NAME"] = "briefready_test_suite"
os.environ["AI_MODE"] = "rule_based"

from app.main import app  # noqa: E402
from app.config import settings  # noqa: E402
from app.database import close_mongo_connection, connect_to_mongo, get_db  # noqa: E402
from app.services.llm.llm_service import LLMService  # noqa: E402
from app.services.llm.response_validator import AIResponseValidator  # noqa: E402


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
        "notifications",
        "activity_logs",
    ]:
        await db[col].delete_many({})

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    await close_mongo_connection()


def test_ai_response_validator_enforces_security_and_handles_invalid_json():
    fenced_json = """```json
    {
      "is_scope_change": true,
      "summary": "Adds wishlist feature",
      "feature_assessments": [],
      "already_included_items": [],
      "new_requirements": ["Wishlist"],
      "affected_deliverables": ["Wishlist UI"],
      "time_impact_explanation": "+2 days",
      "cost_impact_explanation": "+1500",
      "estimated_additional_days": 2,
      "estimated_additional_cost": 1500,
      "comparison": {
        "original_approved_scope": ["Home page"],
        "newly_requested_features": ["Wishlist"],
        "additional_work": ["Wishlist UI"],
        "estimated_time_impact": "+2 days",
        "estimated_cost_impact": "+1500"
      },
      "proposed_scope_change": {
        "title": "Wishlist",
        "description": "Add wishlist",
        "reason": "New feature",
        "client_benefits": "Save items",
        "estimated_days": 2,
        "estimated_cost": 1500,
        "additional_deliverables": [{"title": "Wishlist UI", "description": "Save items"}],
        "supporting_notes": ""
      },
      "ai_can_approve": true,
      "requires_client_approval": false
    }
    ```"""
    validated, parse_status = AIResponseValidator.validate_scope_change(fenced_json)
    assert parse_status == "repaired"
    assert validated.ai_can_approve is False
    assert validated.requires_client_approval is True

    with pytest.raises(ValueError):
        AIResponseValidator.parse_json_payload("not valid json at all")


def test_llm_service_provider_resolution_supports_grok_and_groq(monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "auto")
    monkeypatch.setattr(settings, "grok_api_key", "")
    monkeypatch.setattr(settings, "xai_api_key", "")
    monkeypatch.setattr(settings, "groq_api_key", "")
    monkeypatch.setattr(settings, "openai_api_key", "")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    assert LLMService.active_provider() == "rule_based"

    monkeypatch.setattr(settings, "groq_api_key", "gsk_test_key")
    assert LLMService.active_provider() == "groq"

    monkeypatch.setattr(settings, "grok_api_key", "xai_test_key")
    assert LLMService.active_provider() == "grok"

    monkeypatch.setattr(settings, "ai_mode", "rule_based")
    assert LLMService.active_provider() == "rule_based"


@pytest.mark.asyncio
async def test_complete_llm_requirement_analysis_memory_and_scope_workflow(client: AsyncClient):
    # 1. Register real Client & Freelancer accounts (plus second Client & Freelancer for isolation checks)
    c1 = await client.post(
        "/api/auth/register",
        json={
            "name": "Aarav Mehta",
            "email": "aarav@shopcraft.io",
            "password": "StrongPass123!",
            "role": "client",
            "company": "ShopCraft",
        },
    )
    assert c1.status_code == 201
    c1_headers = {"Authorization": f"Bearer {c1.json()['access_token']}"}

    c2 = await client.post(
        "/api/auth/register",
        json={
            "name": "Other Client",
            "email": "other@client.io",
            "password": "StrongPass123!",
            "role": "client",
            "company": "OtherCo",
        },
    )
    assert c2.status_code == 201
    c2_headers = {"Authorization": f"Bearer {c2.json()['access_token']}"}

    f1 = await client.post(
        "/api/auth/register",
        json={
            "name": "Priya Sharma",
            "email": "priya@devstudio.io",
            "password": "StrongPass123!",
            "role": "freelancer",
            "title": "Senior Full-Stack Engineer",
            "skills": ["React", "FastAPI", "MongoDB"],
            "experience_years": 6,
            "availability": "available",
        },
    )
    assert f1.status_code == 201
    f1_id = f1.json()["user"]["id"]
    f1_headers = {"Authorization": f"Bearer {f1.json()['access_token']}"}

    f2 = await client.post(
        "/api/auth/register",
        json={
            "name": "Other Freelancer",
            "email": "other@dev.io",
            "password": "StrongPass123!",
            "role": "freelancer",
            "skills": ["Vue"],
            "experience_years": 2,
        },
    )
    assert f2.status_code == 201
    f2_headers = {"Authorization": f"Bearer {f2.json()['access_token']}"}

    # 2. Client creates project request & Freelancer accepts
    req_res = await client.post(
        "/api/project-requests",
        headers=c1_headers,
        json={
            "freelancer_id": f1_id,
            "project_title": "ShopCraft E-Commerce Store",
            "project_description": "I need an e-commerce website with product display, a simple shopping cart, and contact page. It should work on mobile.",
            "detailed_requirements": "Storefront with product catalog, simple shopping cart, and contact page.",
            "required_skills": ["React", "FastAPI"],
            "expected_deliverables": ["Storefront UI", "Product Catalog", "Shopping Cart"],
            "currency": "₹",
            "budget": 20000,
            "expected_deadline": "2027-01-15",
        },
    )
    assert req_res.status_code == 201
    req_id = req_res.json()["id"]

    acc_res = await client.post(f"/api/project-requests/{req_id}/accept", headers=f1_headers)
    assert acc_res.status_code == 200
    pid = acc_res.json()["project"]["id"]

    # 3. Freelancer runs LLM Requirement Analysis (Extraction + Ambiguity + Missing Info + Questions)
    analysis_res = await client.post(
        f"/api/projects/{pid}/analysis/requirements",
        headers=f1_headers,
        json={"include_memory": True},
    )
    assert analysis_res.status_code == 200
    analysis = analysis_res.json()

    assert analysis["extraction"]["budget"] == "₹20,000"
    assert "2027-01-15" in analysis["extraction"]["deadline"]
    statuses = {c["status"] for c in analysis["extraction"]["classified_requirements"]}
    assert "Confirmed" in statuses
    assert "Unclear" in statuses or "Needs Client Confirmation" in statuses
    assert len(analysis["ambiguity_detection"]["ambiguities"]) >= 2
    for amb in analysis["ambiguity_detection"]["ambiguities"]:
        assert amb["why_clarification_needed"]

    missing_areas = {m["area"] for m in analysis["missing_info_detection"]["missing_items"]}
    assert "Payment Gateway" in missing_areas
    assert "Product Catalog & Variants" in missing_areas
    # Budget & Timeline are present in DB so they must be resolved, not missing
    assert "Budget" not in missing_areas
    assert "Timeline" not in missing_areas

    gen_questions = analysis["generated_questions"]
    assert len(gen_questions) >= 3
    # Must NOT ask unnecessary question about budget since budget is confirmed
    assert not any("budget range" in q["question"].lower() for q in gen_questions)

    # 4. Freelancer sends clarification questions & Client submits answers
    payment_q = next(q for q in gen_questions if "payment" in q["question"].lower())
    catalog_q = next(q for q in gen_questions if "how many products" in q["question"].lower() or "variants" in q["question"].lower())
    mobile_q = next(q for q in gen_questions if "mobile" in q["question"].lower())

    clar_res = await client.post(
        f"/api/projects/{pid}/clarifications",
        headers=f1_headers,
        json={
            "questions": [
                {"question": payment_q["question"], "context": payment_q["context"]},
                {"question": catalog_q["question"], "context": catalog_q["context"]},
                {"question": mobile_q["question"], "context": mobile_q["context"]},
            ]
        },
    )
    assert clar_res.status_code == 201
    created_qs = clar_res.json()

    ans1 = await client.post(
        f"/api/projects/{pid}/clarifications/{created_qs[0]['id']}/answer",
        headers=c1_headers,
        json={"answer": "Yes, integrate Razorpay for UPI and credit/debit cards."},
    )
    assert ans1.status_code == 200
    ans2 = await client.post(
        f"/api/projects/{pid}/clarifications/{created_qs[1]['id']}/answer",
        headers=c1_headers,
        json={"answer": "Launch with 50 products with size and color variants and stock tracking."},
    )
    assert ans2.status_code == 200
    ans3 = await client.post(
        f"/api/projects/{pid}/clarifications/{created_qs[2]['id']}/answer",
        headers=c1_headers,
        json={"answer": "A responsive mobile browser layout is sufficient, no native app needed."},
    )
    assert ans3.status_code == 200

    # 5. Re-analyze requirements incorporating actual client answers
    re_res = await client.post(
        f"/api/projects/{pid}/analysis/reanalyze-with-answers",
        headers=f1_headers,
        json={"update_brief": True},
    )
    assert re_res.status_code == 200
    re_analysis = re_res.json()
    assert re_analysis["answers_incorporated_count"] == 3

    resolved_areas = {r["area"] for r in re_analysis["missing_info_detection"]["resolved_items"]}
    assert "Payment Gateway" in resolved_areas
    assert "Product Catalog & Variants" in resolved_areas
    remaining_missing = {m["area"] for m in re_analysis["missing_info_detection"]["missing_items"]}
    assert "Payment Gateway" not in remaining_missing
    assert "Product Catalog & Variants" not in remaining_missing
    assert "Razorpay" in re_analysis["extraction"]["third_party_integrations"]

    # Previously asked questions must not be regenerated
    new_q_texts = {q["question"].lower() for q in re_analysis["generated_questions"]}
    assert payment_q["question"].lower() not in new_q_texts

    # 6. Generate & save structured Project Brief, share initial scope, Client approves Version 1
    brief_gen = await client.post(
        f"/api/projects/{pid}/brief/generate",
        headers=f1_headers,
        json={"raw_client_request": analysis["raw_client_request"]},
    )
    assert brief_gen.status_code == 200
    brief_payload = brief_gen.json()["brief"]
    assert brief_payload["project_overview"]
    assert len(brief_payload["project_objectives"]) >= 1
    assert len(brief_payload["functional_scope"]) >= 1
    assert len(brief_payload["technical_scope"]) >= 1
    assert len(brief_payload["dependencies"]) >= 1
    assert brief_payload["budget_and_timeline"]["budget"] == "₹20,000"
    assert any("Razorpay" in r for r in brief_payload["confirmed_requirements"])

    save_brief = await client.put(
        f"/api/projects/{pid}/brief",
        headers=f1_headers,
        json={
            "raw_client_request": analysis["raw_client_request"],
            "ai_mode": brief_gen.json()["ai_mode"],
            "ai_model": brief_gen.json()["ai_model"],
            "brief": brief_payload,
        },
    )
    assert save_brief.status_code == 200

    assert (await client.post(f"/api/projects/{pid}/brief/share-scope", headers=f1_headers)).status_code == 200
    v1_res = await client.post(
        f"/api/projects/{pid}/brief/decide-initial-scope",
        headers=c1_headers,
        json={"decision": "approved", "comments": "Initial v1 scope approved."},
    )
    assert v1_res.status_code == 200
    assert v1_res.json()["current_version"] == 1

    # 7. Client requests an additional feature -> Scope Change Detection Engine analyzes it
    sc_res = await client.post(
        f"/api/projects/{pid}/scope-changes/analyze",
        headers=c1_headers,
        json={
            "requested_change": "Please add product reviews with star ratings and a customer wishlist.",
            "requester_notes": "Would love this for customer engagement.",
        },
    )
    assert sc_res.status_code == 201
    sc = sc_res.json()
    assert sc["status"] == "analyzed"
    assert sc["analysis"]["is_scope_change"] is True
    assert sc["analysis"]["ai_can_approve"] is False
    assert sc["analysis"]["requires_client_approval"] is True
    assert sc["analysis"]["estimated_additional_days"] > 0
    assert sc["analysis"]["estimated_additional_cost"] > 0
    assert len(sc["analysis"]["affected_deliverables"]) >= 1
    assert len(sc["analysis"]["comparison"]["original_approved_scope"]) >= 1

    # Official project budget and version MUST NOT have changed yet
    proj_mid = (await client.get(f"/api/projects/{pid}", headers=c1_headers)).json()
    assert proj_mid["budget"] == 20000
    assert proj_mid["current_version"] == 1

    # 8. Freelancer submits Scope Change Proposal; Freelancer CANNOT approve it
    sub_res = await client.post(
        f"/api/projects/{pid}/scope-changes/{sc['id']}/submit-proposal",
        headers=f1_headers,
        json={
            "title": "Product Reviews & Customer Wishlist",
            "estimated_days": 4,
            "estimated_cost": 3500,
        },
    )
    assert sub_res.status_code == 200
    assert sub_res.json()["status"] == "pending_client_approval"
    assert sub_res.json()["proposal_id"]

    # Freelancer trying to decide/approve must be forbidden (403)
    assert (
        await client.post(
            f"/api/projects/{pid}/scope-changes/{sc['id']}/decide",
            headers=f1_headers,
            json={"decision": "approved", "comments": "Self-approve attempt"},
        )
    ).status_code == 403

    # Official budget still unchanged while pending client approval
    assert (await client.get(f"/api/projects/{pid}", headers=c1_headers)).json()["budget"] == 20000

    # 9. Client approves the Scope Change Proposal -> official scope, budget, deadline & version update!
    dec_res = await client.post(
        f"/api/projects/{pid}/scope-changes/{sc['id']}/decide",
        headers=c1_headers,
        json={"decision": "approved", "comments": "Approved reviews & wishlist addition."},
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["status"] == "approved"

    proj_after = (await client.get(f"/api/projects/{pid}", headers=c1_headers)).json()
    assert proj_after["budget"] == 23500
    assert proj_after["original_budget"] == 20000
    assert proj_after["current_version"] == 2

    versions = (await client.get(f"/api/projects/{pid}/versions", headers=c1_headers)).json()
    assert len(versions) == 2
    assert [v["version_label"] for v in versions] == ["Version 1", "Version 2"]

    approvals = (await client.get(f"/api/projects/{pid}/scope-approvals", headers=c1_headers)).json()
    assert len(approvals) == 2  # initial_scope + scope_change_proposal

    # 10. Second scope change rejected by client -> official scope & budget remain ₹23,500 & Version 2
    sc2_res = await client.post(
        f"/api/projects/{pid}/scope-changes/analyze",
        headers=f1_headers,
        json={"requested_change": "Build a native iOS and Android mobile app."},
    )
    assert sc2_res.status_code == 201
    sc2_id = sc2_res.json()["id"]
    await client.post(
        f"/api/projects/{pid}/scope-changes/{sc2_id}/submit-proposal",
        headers=f1_headers,
        json={"estimated_days": 14, "estimated_cost": 15000},
    )
    rej_res = await client.post(
        f"/api/projects/{pid}/scope-changes/{sc2_id}/decide",
        headers=c1_headers,
        json={"decision": "rejected", "comments": "Out of budget for Phase 1."},
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == "rejected"
    assert (await client.get(f"/api/projects/{pid}", headers=c1_headers)).json()["budget"] == 23500
    assert (await client.get(f"/api/projects/{pid}", headers=c1_headers)).json()["current_version"] == 2

    # 11. Project Conversation Memory & LLM Analysis History + Strict Cross-Project Isolation
    mem_res = await client.get(f"/api/projects/{pid}/memory", headers=c1_headers)
    assert mem_res.status_code == 200
    mem = mem_res.json()
    entry_types = {e["entry_type"] for e in mem["timeline"]}
    assert "client_request" in entry_types
    assert "clarification_question" in entry_types
    assert "client_answer" in entry_types
    assert "scope_request" in entry_types
    assert "scope_decision" in entry_types

    hist_res = await client.get(f"/api/projects/{pid}/analysis/history", headers=f1_headers)
    assert hist_res.status_code == 200
    assert len(hist_res.json()) >= 4

    # Unauthorized Client Beta and Freelancer Other must be blocked from Project A's analysis, memory, and scope changes
    assert (await client.get(f"/api/projects/{pid}/analysis/requirements", headers=c2_headers)).status_code == 403
    assert (await client.get(f"/api/projects/{pid}/memory", headers=c2_headers)).status_code == 403
    assert (await client.get(f"/api/projects/{pid}/scope-changes", headers=f2_headers)).status_code == 403
