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
    for col in ["users", "projects"]:
        await db[col].delete_many({})

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    await close_mongo_connection()


@pytest.mark.asyncio
async def test_domain_based_freelancer_segregation_and_smart_sorting(client: AsyncClient):
    c_res = await client.post(
        "/api/auth/register",
        json={
            "name": "Test Client",
            "email": "client@domaincheck.com",
            "password": "Password123!",
            "role": "client",
        },
    )
    assert c_res.status_code == 201
    c_headers = {"Authorization": f"Bearer {c_res.json()['access_token']}"}

    profiles = [
        ("Nandini", "nandini@domaincheck.com", "Full Stack Developer", ["React", "JavaScript", "Python", "FastAPI", "MongoDB"], 2, "available"),
        ("Rahul Sharma", "rahul@domaincheck.com", "Full Stack Developer", ["Node.js", "Python", "MongoDB"], 3, "available"),
        ("Priya Reddy", "priya@domaincheck.com", "UI/UX Designer", ["Figma", "Adobe XD", "Photoshop"], 2, "part_time"),
        ("Arjun Kumar", "arjun@domaincheck.com", "Python Developer", ["Python", "Django", "FastAPI", "SQL"], 1, "available"),
        ("Sneha Patel", "sneha@domaincheck.com", "Frontend Developer", ["HTML", "CSS", "JavaScript", "React"], 4, "busy"),
        ("Karthik Rao", "karthik@domaincheck.com", "AI/ML Engineer", ["Python", "Machine Learning", "NLP", "LLM"], 6, "available"),
        ("Vikram Java", "vikram@domaincheck.com", "Java Developer", ["Java", "Spring Boot", "MySQL"], 5, "available"),
    ]
    for name, email, title, skills, years, avail in profiles:
        res = await client.post(
            "/api/auth/register",
            json={
                "name": name,
                "email": email,
                "password": "Password123!",
                "role": "freelancer",
                "title": title,
                "skills": skills,
                "experience": f"{title} profile",
                "experience_years": years,
                "availability": avail,
            },
        )
        assert res.status_code == 201

    # Insert an inactive and a deleted freelancer directly to ensure they are excluded
    db = get_db()
    await db.users.insert_many(
        [
            {
                "id": "inactive-fl",
                "name": "Inactive Dev",
                "email": "inactive@domaincheck.com",
                "password_hash": "x",
                "role": "freelancer",
                "title": "Python Developer",
                "skills": ["Python"],
                "is_active": False,
            },
            {
                "id": "deleted-fl",
                "name": "Deleted Dev",
                "email": "deleted@domaincheck.com",
                "password_hash": "x",
                "role": "freelancer",
                "title": "React Developer",
                "skills": ["React"],
                "is_deleted": True,
            },
        ]
    )

    # 1. All active freelancers returned, no client or inactive/deleted accounts
    all_fl = (await client.get("/api/freelancers", headers=c_headers)).json()
    assert len(all_fl) == 7
    names = {f["name"] for f in all_fl}
    assert "Test Client" not in names
    assert "Inactive Dev" not in names
    assert "Deleted Dev" not in names

    # 2. Category catalog has all 13 categories
    dom_res = (await client.get("/api/freelancers/domains", headers=c_headers)).json()
    assert dom_res["total_freelancers"] == 7
    cat_names = {c["name"] for c in dom_res["categories"]}
    for expected_cat in [
        "Full Stack Development",
        "Frontend Development",
        "Backend Development",
        "Java Development",
        "Python Development",
        "AI / Machine Learning",
        "Data Science",
        "Web Development",
        "Mobile App Development",
        "UI / UX Design",
        "Database Development",
        "Cloud Computing",
        "Cybersecurity",
    ]:
        assert expected_cat in cat_names

    # 3. Search By: name, title, skills, domain
    by_name = (await client.get("/api/freelancers?q=Priya&search_by=name", headers=c_headers)).json()
    assert [f["name"] for f in by_name] == ["Priya Reddy"]

    by_title = (await client.get("/api/freelancers?q=Java&search_by=title", headers=c_headers)).json()
    assert [f["name"] for f in by_title] == ["Vikram Java"]

    by_skill = (await client.get("/api/freelancers?q=Figma&search_by=skills", headers=c_headers)).json()
    assert [f["name"] for f in by_skill] == ["Priya Reddy"]

    by_domain = (await client.get("/api/freelancers?q=AI / Machine Learning&search_by=domain", headers=c_headers)).json()
    assert [f["name"] for f in by_domain] == ["Karthik Rao"]

    # 4. Smart Highlighting & Sorting: Full Stack Development moves matching to TOP, keeps all 7 visible!
    fs_sorted = (
        await client.get("/api/freelancers?prioritize_category=Full Stack Development", headers=c_headers)
    ).json()
    assert len(fs_sorted) == 7
    assert fs_sorted[0]["matches_selected_category"] is True
    assert fs_sorted[1]["matches_selected_category"] is True
    top_two_names = {fs_sorted[0]["name"], fs_sorted[1]["name"]}
    assert {"Nandini", "Rahul Sharma"}.issubset(top_two_names) or "Nandini" in top_two_names
    assert fs_sorted[-1]["matches_selected_category"] is False

    # Switching to UI / UX Design reorders Priya Reddy to TOP while keeping all 7 visible
    ui_sorted = (await client.get("/api/freelancers?prioritize_category=UI / UX Design", headers=c_headers)).json()
    assert len(ui_sorted) == 7
    assert ui_sorted[0]["name"] == "Priya Reddy"
    assert ui_sorted[0]["matches_selected_category"] is True
    assert all(f["matches_selected_category"] is False for f in ui_sorted[1:])

    # 5. Experience range & availability filters
    fresher_only = (await client.get("/api/freelancers?experience_range=fresher", headers=c_headers)).json()
    assert [f["name"] for f in fresher_only] == ["Arjun Kumar"]

    five_plus = (await client.get("/api/freelancers?experience_range=5+", headers=c_headers)).json()
    assert {f["name"] for f in five_plus} == {"Karthik Rao", "Vikram Java"}

    busy_only = (await client.get("/api/freelancers?availability=busy", headers=c_headers)).json()
    assert [f["name"] for f in busy_only] == ["Sneha Patel"]
