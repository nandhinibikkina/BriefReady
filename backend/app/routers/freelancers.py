from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from ..database import get_db
from ..dependencies import get_current_user
from ..models.user import FreelancerPublicOut
from ..services.domain_service import (
    build_domain_groups,
    classify_freelancer_domains,
    freelancer_matches_category,
    get_category_catalog,
    get_domain_meta,
)

router = APIRouter(prefix="/api/freelancers", tags=["Freelancer Directory"])


async def _enrich_freelancer(db: AsyncIOMotorDatabase, user: Dict[str, Any]) -> Dict[str, Any]:
    fid = user["id"]
    completed_count = await db.projects.count_documents({"freelancer_id": fid, "status": "completed"})
    active_count = await db.projects.count_documents(
        {"freelancer_id": fid, "status": {"$in": ["brief_pending", "scope_review", "planning", "active"]}}
    )
    domain_info = classify_freelancer_domains(user)
    return {
        "id": fid,
        "name": user.get("name", ""),
        "email": user.get("email", ""),
        "title": user.get("title", ""),
        "skills": user.get("skills", []),
        "experience": user.get("experience", ""),
        "experience_years": int(user.get("experience_years", 0) or 0),
        "portfolio_url": user.get("portfolio_url", ""),
        "availability": user.get("availability", "available"),
        "bio": user.get("bio", ""),
        "avatar_url": user.get("avatar_url") or user.get("profile_photo") or "",
        **domain_info,
        "matches_selected_category": False,
        "completed_projects_count": completed_count,
        "active_projects_count": active_count,
        "created_at": user.get("created_at", ""),
    }


def _matches_search(enriched: Dict[str, Any], q_lower: str, search_by: str) -> bool:
    if not q_lower:
        return True
    name_val = (enriched.get("name") or "").lower()
    title_val = (enriched.get("title") or "").lower()
    skills_val = " ".join(enriched.get("skills") or []).lower()
    domain_val = f"{enriched.get('primary_domain', '')} {' '.join(enriched.get('domains') or [])}".lower()
    bio_exp = f"{enriched.get('bio', '')} {enriched.get('experience', '')}".lower()

    sb = (search_by or "all").strip().lower()
    if sb == "name":
        return q_lower in name_val
    if sb == "title":
        return q_lower in title_val
    if sb == "skills":
        return q_lower in skills_val
    if sb in ("domain", "category"):
        return q_lower in domain_val
    haystack = f"{name_val} {title_val} {skills_val} {domain_val} {bio_exp}"
    return q_lower in haystack


def _matches_experience_range(years: int, experience_range: Optional[str]) -> bool:
    if not experience_range or experience_range in ("all", "any"):
        return True
    er = experience_range.strip().lower()
    if er == "fresher":
        return years <= 1
    if er in ("1-2", "1_2"):
        return 1 <= years <= 2
    if er in ("3-5", "3_5"):
        return 3 <= years <= 5
    if er in ("5+", "5", "5_plus", "5plus"):
        return years >= 5
    return True


async def _query_filtered_freelancers(
    db: AsyncIOMotorDatabase,
    *,
    q: Optional[str] = None,
    search_by: str = "all",
    skill: Optional[str] = None,
    domain: Optional[str] = None,
    include_secondary: bool = False,
    prioritize_category: Optional[str] = None,
    min_experience: Optional[int] = None,
    experience_range: Optional[str] = None,
    availability: Optional[str] = None,
) -> List[Dict[str, Any]]:
    # Exclude deleted or inactive accounts and strictly return freelancer accounts
    query: Dict[str, Any] = {
        "role": "freelancer",
        "is_deleted": {"$ne": True},
        "is_active": {"$ne": False},
    }
    if availability and availability != "all":
        query["availability"] = availability
    if min_experience is not None and min_experience > 0:
        query["experience_years"] = {"$gte": min_experience}

    docs = await db.users.find(query, {"_id": 0, "password_hash": 0}).sort("created_at", -1).to_list(length=500)

    q_lower = (q or "").strip().lower()
    skill_lower = (skill or "").strip().lower()
    domain_filter = (domain or "").strip().lower()
    prio_cat = (prioritize_category or "").strip()

    results = []
    for doc in docs:
        enriched = await _enrich_freelancer(db, doc)
        skills_list = enriched.get("skills") or []

        if not _matches_search(enriched, q_lower, search_by):
            continue

        if skill_lower and not any(skill_lower in s.lower() for s in skills_list):
            continue

        if not _matches_experience_range(enriched["experience_years"], experience_range):
            continue

        if domain_filter and domain_filter not in ("all", "all categories", "all domains"):
            target_meta = get_domain_meta(domain_filter)
            target_name = target_meta["name"].lower()
            target_slug = target_meta["slug"].lower()
            if include_secondary:
                if not freelancer_matches_category(enriched, target_name):
                    continue
            else:
                if (
                    enriched.get("primary_domain", "").lower() not in (domain_filter, target_name)
                    and enriched.get("primary_domain_slug", "").lower() != target_slug
                ):
                    continue

        if prio_cat and prio_cat.lower() not in ("all", "all categories", "all domains"):
            enriched["matches_selected_category"] = freelancer_matches_category(enriched, prio_cat)
        else:
            enriched["matches_selected_category"] = False

        results.append(enriched)

    if prio_cat and prio_cat.lower() not in ("all", "all categories", "all domains"):
        target_meta = get_domain_meta(prio_cat)
        target_name = target_meta["name"].lower()
        # Sort: primary domain exact match first, then secondary category match, then remaining freelancers
        results.sort(
            key=lambda f: (
                0 if f.get("matches_selected_category") else 1,
                0 if f.get("primary_domain", "").lower() == target_name else 1,
                -(f.get("experience_years") or 0),
            )
        )

    return results


@router.get("/domains")
async def list_freelancers_by_domain(
    q: Optional[str] = Query(default=None, description="Search query"),
    search_by: str = Query(default="all", description="all | name | title | skills | domain"),
    skill: Optional[str] = Query(default=None, description="Filter by technology/skill"),
    min_experience: Optional[int] = Query(default=None, ge=0, description="Minimum years of experience"),
    experience_range: Optional[str] = Query(default=None, description="fresher | 1-2 | 3-5 | 5+"),
    availability: Optional[str] = Query(default=None),
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Fetch all active registered freelancers from MongoDB and provide category catalog + domain groups."""
    freelancers = await _query_filtered_freelancers(
        db,
        q=q,
        search_by=search_by,
        skill=skill,
        min_experience=min_experience,
        experience_range=experience_range,
        availability=availability,
    )
    domain_groups = build_domain_groups(freelancers)
    categories = get_category_catalog(freelancers)
    return {
        "total_freelancers": len(freelancers),
        "domains": domain_groups,
        "categories": categories,
    }


@router.get("", response_model=List[FreelancerPublicOut])
async def list_freelancers(
    q: Optional[str] = Query(default=None, description="Search query"),
    search_by: str = Query(default="all", description="all | name | title | skills | domain"),
    skill: Optional[str] = Query(default=None, description="Filter by technology/skill"),
    domain: Optional[str] = Query(default=None, description="Strict filter by domain name or slug"),
    include_secondary: bool = Query(default=False, description="Include freelancers whose secondary skills match the domain"),
    prioritize_category: Optional[str] = Query(
        default=None,
        description="Highlight and sort matching category freelancers to the top while keeping all freelancers visible",
    ),
    min_experience: Optional[int] = Query(default=None, ge=0, description="Minimum years of experience"),
    experience_range: Optional[str] = Query(default=None, description="fresher | 1-2 | 3-5 | 5+"),
    availability: Optional[str] = Query(default=None),
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """List active registered freelancers from MongoDB with search, filtering, and smart category sorting."""
    return await _query_filtered_freelancers(
        db,
        q=q,
        search_by=search_by,
        skill=skill,
        domain=domain,
        include_secondary=include_secondary,
        prioritize_category=prioritize_category,
        min_experience=min_experience,
        experience_range=experience_range,
        availability=availability,
    )


@router.get("/{freelancer_id}", response_model=FreelancerPublicOut)
async def get_freelancer_profile(
    freelancer_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    doc = await db.users.find_one(
        {
            "id": freelancer_id,
            "role": "freelancer",
            "is_deleted": {"$ne": True},
            "is_active": {"$ne": False},
        },
        {"_id": 0, "password_hash": 0},
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Freelancer profile not found.")
    return await _enrich_freelancer(db, doc)
