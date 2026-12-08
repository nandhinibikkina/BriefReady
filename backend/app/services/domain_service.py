import re
from typing import Any, Dict, List, Tuple


DOMAIN_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "Full Stack Development",
        "slug": "full-stack-development",
        "aliases": ["full stack", "fullstack", "full-stack"],
        "description": "End-to-end web engineers building frontend UIs, backend APIs, and databases.",
        "title_keywords": ["full stack", "full-stack", "fullstack", "mern", "mean"],
        "skills": [
            "react", "node.js", "nodejs", "python", "mongodb", "fastapi", "django",
            "express", "next.js", "nextjs", "postgresql", "javascript", "typescript", "sql",
        ],
        "key_skills_display": ["React", "Node.js", "Python", "MongoDB"],
        "requires_multi_layer": True,
    },
    {
        "name": "Frontend Development",
        "slug": "frontend-development",
        "aliases": ["frontend", "front-end"],
        "description": "Client-side specialists crafting responsive web apps with HTML, CSS, JavaScript, and React.",
        "title_keywords": ["frontend", "front-end", "front end", "react developer", "ui developer", "angular developer", "vue developer"],
        "skills": ["html", "css", "javascript", "typescript", "react", "tailwind", "tailwind css", "vue", "angular", "next.js", "redux"],
        "key_skills_display": ["HTML", "CSS", "JavaScript", "React"],
        "requires_multi_layer": False,
    },
    {
        "name": "Backend Development",
        "slug": "backend-development",
        "aliases": ["backend", "back-end"],
        "description": "Server-side engineers designing APIs, authentication, and distributed services.",
        "title_keywords": ["backend", "back-end", "back end", "api developer", "node developer", "server developer"],
        "skills": ["node.js", "nodejs", "express", "fastapi", "django", "flask", "spring", "go", "golang", "postgresql", "mysql", "mongodb", "sql", "rest api", "graphql"],
        "key_skills_display": ["Node.js", "FastAPI", "Django", "SQL"],
        "requires_multi_layer": False,
    },
    {
        "name": "Java Development",
        "slug": "java-development",
        "aliases": ["java"],
        "description": "Enterprise backend and microservice developers building with Java and Spring Boot.",
        "title_keywords": ["java developer", "java engineer", "spring boot", "java"],
        "skills": ["java", "spring", "spring boot", "hibernate", "maven", "gradle", "microservices", "j2ee"],
        "key_skills_display": ["Java", "Spring Boot", "Hibernate", "Microservices"],
        "requires_multi_layer": False,
    },
    {
        "name": "Python Development",
        "slug": "python-development",
        "aliases": ["python"],
        "description": "Python specialists building Django, FastAPI, Flask, automation, and SQL backends.",
        "title_keywords": ["python developer", "python engineer", "django developer", "fastapi developer", "python"],
        "skills": ["python", "django", "fastapi", "flask", "sql", "postgresql", "celery", "sqlalchemy", "rest api"],
        "key_skills_display": ["Python", "Django", "FastAPI", "SQL"],
        "requires_multi_layer": False,
    },
    {
        "name": "AI / Machine Learning",
        "slug": "ai-machine-learning",
        "aliases": ["ai-ml-engineering", "ai/ml", "ai ml", "machine learning", "llm"],
        "description": "Engineers building machine learning models, NLP pipelines, and LLM-powered systems.",
        "title_keywords": ["ai/ml", "ai ml", "ml engineer", "machine learning", "ai engineer", "nlp", "llm", "deep learning"],
        "skills": ["machine learning", "nlp", "llm", "deep learning", "tensorflow", "pytorch", "langchain", "rag", "scikit-learn", "openai", "python"],
        "key_skills_display": ["Python", "Machine Learning", "NLP", "LLM"],
        "requires_multi_layer": False,
    },
    {
        "name": "Data Science",
        "slug": "data-science",
        "aliases": ["data-analytics", "data analyst"],
        "description": "Data scientists and analysts specializing in statistics, pandas, visualization, and modeling.",
        "title_keywords": ["data scientist", "data science", "data analyst", "analytics engineer"],
        "skills": ["data science", "pandas", "numpy", "scikit-learn", "matplotlib", "seaborn", "power bi", "tableau", "statistics", "jupyter", "python", "sql"],
        "key_skills_display": ["Python", "Pandas", "SQL", "Data Visualization"],
        "requires_multi_layer": False,
    },
    {
        "name": "Web Development",
        "slug": "web-development",
        "aliases": ["web developer", "web design"],
        "description": "Web developers building responsive websites, CMS platforms, and e-commerce portals.",
        "title_keywords": ["web developer", "web designer", "wordpress", "shopify", "webflow"],
        "skills": ["html", "css", "javascript", "react", "wordpress", "shopify", "php", "laravel", "webflow", "bootstrap"],
        "key_skills_display": ["HTML", "CSS", "JavaScript", "React"],
        "requires_multi_layer": False,
    },
    {
        "name": "Mobile App Development",
        "slug": "mobile-development",
        "aliases": ["mobile", "app development"],
        "description": "Cross-platform and native iOS/Android mobile app developers.",
        "title_keywords": ["mobile", "flutter", "react native", "android", "ios", "app developer"],
        "skills": ["flutter", "react native", "dart", "android", "ios", "swift", "kotlin", "firebase"],
        "key_skills_display": ["Flutter", "React Native", "Android", "iOS"],
        "requires_multi_layer": False,
    },
    {
        "name": "UI / UX Design",
        "slug": "ui-ux-design",
        "aliases": ["ui/ux design", "ui ux", "ui/ux"],
        "description": "Product and interface designers specializing in Figma, Adobe XD, Photoshop, and user flows.",
        "title_keywords": ["ui/ux", "ui / ux", "ui ux", "ux designer", "ui designer", "product designer", "graphic designer"],
        "skills": ["figma", "adobe xd", "photoshop", "ui design", "ux design", "wireframing", "prototyping", "sketch", "illustrator", "user research"],
        "key_skills_display": ["Figma", "Adobe XD", "Photoshop", "UI Design"],
        "requires_multi_layer": False,
    },
    {
        "name": "Database Development",
        "slug": "database-development",
        "aliases": ["database", "dba"],
        "description": "Database architects and SQL/NoSQL engineers optimizing schemas, queries, and data pipelines.",
        "title_keywords": ["database", "dba", "data engineer", "sql developer"],
        "skills": ["sql", "mysql", "postgresql", "mongodb", "oracle", "redis", "dynamodb", "database design", "etl"],
        "key_skills_display": ["SQL", "MongoDB", "PostgreSQL", "MySQL"],
        "requires_multi_layer": False,
    },
    {
        "name": "Cloud Computing",
        "slug": "cloud-computing",
        "aliases": ["devops-cloud", "devops", "cloud"],
        "description": "Cloud architects, DevOps, containerization, and CI/CD infrastructure specialists.",
        "title_keywords": ["cloud", "devops", "aws", "azure", "gcp", "sre", "infrastructure"],
        "skills": ["aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ci/cd", "linux", "nginx", "cloud computing"],
        "key_skills_display": ["AWS", "Docker", "Kubernetes", "CI/CD"],
        "requires_multi_layer": False,
    },
    {
        "name": "Cybersecurity",
        "slug": "cybersecurity",
        "aliases": ["security", "infosec"],
        "description": "Security engineers specializing in penetration testing, OWASP, AppSec, and compliance.",
        "title_keywords": ["cybersecurity", "cyber security", "security engineer", "penetration tester", "ethical hacker", "infosec"],
        "skills": ["cybersecurity", "penetration testing", "owasp", "network security", "kali linux", "siem", "vulnerability assessment", "appsec"],
        "key_skills_display": ["OWASP", "Penetration Testing", "Network Security", "AppSec"],
        "requires_multi_layer": False,
    },
]

_FALLBACK_DOMAIN = {
    "name": "General Software Development",
    "slug": "general-development",
    "aliases": [],
    "description": "Independent software specialists across multiple technologies.",
    "key_skills_display": [],
}

_FRONTEND_SIGNALS = {
    "react", "html", "css", "javascript", "typescript", "vue", "angular",
    "next.js", "nextjs", "tailwind", "tailwind css",
}
_BACKEND_OR_DB_SIGNALS = {
    "node.js", "nodejs", "python", "fastapi", "django", "flask", "express",
    "mongodb", "postgresql", "mysql", "sql", "java", "spring", "spring boot",
}


def _skill_matches(skill_lower: str, domain_skill: str) -> bool:
    if skill_lower == domain_skill:
        return True
    return bool(re.search(rf"(?:^|[^a-z0-9]){re.escape(domain_skill)}(?:[^a-z0-9]|$)", skill_lower))


def _score_domain(
    domain_def: Dict[str, Any],
    *,
    title_lower: str,
    skills_lower: List[str],
    exp_lower: str,
) -> Tuple[float, List[int]]:
    score = 0.0
    matched_skills: List[int] = []

    for kw in domain_def["title_keywords"]:
        if re.search(rf"(?:^|\b){re.escape(kw)}(?:\b|$)", title_lower):
            score += 12.0
            break
        if kw in title_lower:
            score += 9.0
            break

    for s_orig_idx, s_low in enumerate(skills_lower):
        for d_skill in domain_def["skills"]:
            if _skill_matches(s_low, d_skill):
                # Python/SQL alone should not overpower dedicated AI/ML, Data Science, or Full Stack roles
                if d_skill in ("python", "sql") and domain_def["name"] in (
                    "Full Stack Development",
                    "AI / Machine Learning",
                    "Data Science",
                    "Database Development",
                ):
                    weight = 1.2
                elif d_skill in ("html", "css", "javascript", "react") and domain_def["name"] == "Web Development":
                    weight = 2.0
                else:
                    weight = 3.0
                score += weight
                matched_skills.append(s_orig_idx)
                break

    for kw in domain_def["title_keywords"]:
        if kw in exp_lower:
            score += 2.0
            break

    if domain_def.get("requires_multi_layer"):
        has_fe = any(any(_skill_matches(s, f) for f in _FRONTEND_SIGNALS) for s in skills_lower)
        has_be = any(any(_skill_matches(s, b) for b in _BACKEND_OR_DB_SIGNALS) for s in skills_lower)
        has_fs_title = any(kw in title_lower for kw in domain_def["title_keywords"])
        if has_fe and has_be:
            score += 4.5
        elif not has_fs_title:
            score *= 0.4

    return score, matched_skills


def classify_freelancer_domains(user_doc: Dict[str, Any]) -> Dict[str, Any]:
    """
    Classify a MongoDB freelancer user document into primary_domain, domains list,
    slug, and matched domain skills using title, skills, experience, and bio.
    """
    skills_raw = [str(s).strip() for s in (user_doc.get("skills") or []) if str(s).strip()]
    skills_lower = [s.lower() for s in skills_raw]
    title_lower = (user_doc.get("title") or "").strip().lower()
    exp_lower = f"{user_doc.get('experience') or ''} {user_doc.get('bio') or ''}".strip().lower()

    scored: List[Tuple[float, Dict[str, Any], List[int]]] = []
    for d_def in DOMAIN_DEFINITIONS:
        sc, matched_indices = _score_domain(
            d_def,
            title_lower=title_lower,
            skills_lower=skills_lower,
            exp_lower=exp_lower,
        )
        if sc > 0:
            scored.append((sc, d_def, matched_indices))

    scored.sort(key=lambda item: (-item[0], DOMAIN_DEFINITIONS.index(item[1])))

    if not scored:
        return {
            "primary_domain": _FALLBACK_DOMAIN["name"],
            "primary_domain_slug": _FALLBACK_DOMAIN["slug"],
            "domains": [_FALLBACK_DOMAIN["name"]],
            "matched_domain_skills": skills_raw[:4],
        }

    top_score, top_domain, top_indices = scored[0]
    matched_domain_skills = [skills_raw[i] for i in dict.fromkeys(top_indices) if i < len(skills_raw)]

    domains_list = [top_domain["name"]]
    for sc, d_def, indices in scored[1:]:
        # Avoid falsely tagging a dedicated Python/AI dev with Full Stack unless they actually have multi-layer skills or full stack title
        if d_def["name"] == "Full Stack Development":
            has_fe = any(any(_skill_matches(s, f) for f in _FRONTEND_SIGNALS) for s in skills_lower)
            has_be = any(any(_skill_matches(s, b) for b in _BACKEND_OR_DB_SIGNALS) for s in skills_lower)
            if not (has_fe and has_be) and not any(kw in title_lower for kw in d_def["title_keywords"]):
                continue
        if sc >= 3.0 and (len(indices) >= 1 or sc >= top_score * 0.35):
            if d_def["name"] not in domains_list:
                domains_list.append(d_def["name"])

    return {
        "primary_domain": top_domain["name"],
        "primary_domain_slug": top_domain["slug"],
        "domains": domains_list,
        "matched_domain_skills": matched_domain_skills or skills_raw[:4],
    }


def get_domain_meta(domain_name: str) -> Dict[str, Any]:
    needle = (domain_name or "").strip().lower()
    for d in DOMAIN_DEFINITIONS:
        if (
            d["name"].lower() == needle
            or d["slug"].lower() == needle
            or needle in [a.lower() for a in d.get("aliases", [])]
        ):
            return d
    return _FALLBACK_DOMAIN


def freelancer_matches_category(freelancer: Dict[str, Any], category: str) -> bool:
    """Return True if a freelancer's primary domain, secondary domains, title, or skills match the category."""
    if not category or category.strip().lower() in ("all", "all categories", "all domains"):
        return False
    meta = get_domain_meta(category)
    target_name = meta["name"].lower()
    target_slug = meta["slug"].lower()

    if freelancer.get("primary_domain", "").lower() == target_name or freelancer.get("primary_domain_slug", "").lower() == target_slug:
        return True
    if any(d.lower() == target_name for d in (freelancer.get("domains") or [])):
        return True

    # Direct title / skill overlap check against catalog definition
    if meta is not _FALLBACK_DOMAIN:
        title_lower = (freelancer.get("title") or "").lower()
        skills_lower = [str(s).strip().lower() for s in (freelancer.get("skills") or [])]
        if any(kw in title_lower for kw in meta.get("title_keywords", [])):
            return True
        if meta.get("requires_multi_layer"):
            has_fe = any(any(_skill_matches(s, f) for f in _FRONTEND_SIGNALS) for s in skills_lower)
            has_be = any(any(_skill_matches(s, b) for b in _BACKEND_OR_DB_SIGNALS) for s in skills_lower)
            return has_fe and has_be
        matched_count = sum(1 for s in skills_lower if any(_skill_matches(s, ds) for ds in meta.get("skills", [])))
        return matched_count >= 1
    return False


def get_category_catalog(freelancers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Return all 13 standard categories with live matching counts from MongoDB freelancers."""
    catalog: List[Dict[str, Any]] = []
    for d_def in DOMAIN_DEFINITIONS:
        matching = [fl for fl in freelancers if freelancer_matches_category(fl, d_def["name"])]
        primary_count = sum(1 for fl in freelancers if fl.get("primary_domain") == d_def["name"])
        catalog.append(
            {
                "name": d_def["name"],
                "slug": d_def["slug"],
                "description": d_def["description"],
                "key_skills": d_def.get("key_skills_display", []),
                "count": len(matching),
                "primary_count": primary_count,
            }
        )
    return catalog


def build_domain_groups(freelancers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Segregate enriched freelancer records into ordered domain buckets from MongoDB results.
    """
    buckets: Dict[str, List[Dict[str, Any]]] = {}
    for fl in freelancers:
        dom = fl.get("primary_domain") or _FALLBACK_DOMAIN["name"]
        buckets.setdefault(dom, []).append(fl)

    ordered_groups: List[Dict[str, Any]] = []
    seen = set()

    for d_def in DOMAIN_DEFINITIONS + [_FALLBACK_DOMAIN]:
        name = d_def["name"]
        if name in buckets:
            seen.add(name)
            ordered_groups.append(
                {
                    "name": name,
                    "slug": d_def["slug"],
                    "description": d_def["description"],
                    "key_skills": d_def.get("key_skills_display", []),
                    "count": len(buckets[name]),
                    "freelancers": buckets[name],
                }
            )

    for name, items in buckets.items():
        if name not in seen:
            meta = get_domain_meta(name)
            ordered_groups.append(
                {
                    "name": name,
                    "slug": meta["slug"],
                    "description": meta["description"],
                    "key_skills": meta.get("key_skills_display", []),
                    "count": len(items),
                    "freelancers": items,
                }
            )

    return ordered_groups
