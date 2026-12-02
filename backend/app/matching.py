"""
Explainable Hybrid AI Collaboration Matching Engine.

Combines:
1. Structured skill overlap (exact + normalized skill tokens)
2. Semantic similarity via NumPy TF-IDF cosine similarity (domain/bio/interests/description)
3. Academic discipline complementarity (interdisciplinary school match)
4. Schedule & commitment compatibility (weekly hours alignment)
5. Project category preference alignment

Safety & Fairness Guardrails:
- Deterministic rule-based fallback if semantic engine is disabled or raises an exception.
- Strictly excludes sensitive attributes (never collects, infers, or scores on caste, religion,
  gender, disability, or CGPA).
- Advisory only: never auto-rejects applicants or makes recruitment decisions.
- Every recommendation includes a human-readable explanation string.
"""

import json
import math
import re
from collections import Counter
from typing import Any, List
import numpy as np


TOKEN_RE = re.compile(r"[a-z0-9+#]{2,}")
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "using", "based",
    "project", "student", "students", "looking", "need", "team", "vit", "vellore",
    "will", "have", "are", "can", "our", "your", "their", "work", "building",
}


def _tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall((text or "").lower()) if t not in STOPWORDS]


def _safe_json_list(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except Exception:
            pass
    return []


def compute_tfidf_cosine(query_text: str, doc_texts: list[str]) -> list[float]:
    """Pure NumPy TF-IDF cosine similarity (zero external API latency or cost)."""
    if not doc_texts:
        return []
    docs_tokens = [_tokenize(d) for d in doc_texts]
    q_tokens = _tokenize(query_text)
    if not q_tokens:
        return [0.0] * len(doc_texts)

    vocab: dict[str, int] = {}
    for toks in [q_tokens] + docs_tokens:
        for t in toks:
            if t not in vocab:
                vocab[t] = len(vocab)
    if not vocab:
        return [0.0] * len(doc_texts)

    n_docs = len(doc_texts) + 1
    df = np.zeros(len(vocab), dtype=np.float64)
    for toks in [q_tokens] + docs_tokens:
        for t in set(toks):
            df[vocab[t]] += 1.0
    idf = np.log((1.0 + n_docs) / (1.0 + df)) + 1.0

    def _vec(toks: list[str]) -> np.ndarray:
        v = np.zeros(len(vocab), dtype=np.float64)
        if not toks:
            return v
        counts = Counter(toks)
        total = float(len(toks))
        for t, c in counts.items():
            v[vocab[t]] = (c / total) * idf[vocab[t]]
        norm = np.linalg.norm(v)
        return v / norm if norm > 0 else v

    qv = _vec(q_tokens)
    scores: list[float] = []
    for toks in docs_tokens:
        dv = _vec(toks)
        sim = float(np.dot(qv, dv))
        scores.append(max(0.0, min(1.0, sim)))
    return scores


def _build_explanation(
    matched_skills: list[str],
    school_match: bool,
    school_code: str,
    commitment_match: bool,
    semantic_score: float,
    category_match: bool,
    mode: str,
) -> str:
    reasons: list[str] = []
    if matched_skills:
        top = ", ".join(matched_skills[:3])
        reasons.append(f"your experience with {top} matches the required skills")
    if school_match and school_code:
        reasons.append(f"your academic school ({school_code}) is explicitly sought for interdisciplinary balance")
    if commitment_match:
        reasons.append("your weekly availability aligns with the project schedule")
    if category_match:
        reasons.append("it matches your preferred project category")
    if semantic_score >= 0.18 and mode == "HYBRID_AI":
        reasons.append("your research interests and bio closely align with the project domain")

    if not reasons:
        return "Recommended as an active interdisciplinary opportunity open across VIT Vellore schools."
    prefix = "Recommended because " if mode == "HYBRID_AI" else "Recommended (deterministic fallback) because "
    if len(reasons) == 1:
        return f"{prefix}{reasons[0]}."
    return f"{prefix}{', '.join(reasons[:-1])}, and {reasons[-1]}."


def recommend_projects_for_user(
    user_profile: dict,
    candidate_projects: list[dict],
    ai_enabled: bool = True,
    limit: int = 10,
) -> dict:
    """
    Ranks open projects for a student/researcher using hybrid matching with
    automatic deterministic fallback when AI semantic scoring is disabled.
    """
    user_skills_raw = (
        user_profile.get("skills", [])
        + _safe_json_list(user_profile.get("programming_languages"))
        + _safe_json_list(user_profile.get("tools_technologies"))
        + _safe_json_list(user_profile.get("non_technical_skills"))
        + _safe_json_list(user_profile.get("domain_expertise"))
    )
    user_skills_map = {s.lower(): s for s in user_skills_raw if s}
    user_school = (user_profile.get("school_code") or "").upper()
    user_hours = int(user_profile.get("availability_hours_week") or 8)
    user_pref_cats = set(_safe_json_list(user_profile.get("preferred_categories")))

    user_text = " ".join([
        user_profile.get("headline", ""),
        user_profile.get("bio", ""),
        " ".join(_safe_json_list(user_profile.get("research_interests"))),
        " ".join(user_skills_raw),
    ])

    mode = "HYBRID_AI" if ai_enabled else "DETERMINISTIC_FALLBACK"
    semantic_scores = [0.0] * len(candidate_projects)
    if ai_enabled and candidate_projects:
        try:
            doc_texts = [
                " ".join([
                    p.get("title", ""),
                    p.get("short_summary", ""),
                    p.get("detailed_description", ""),
                    " ".join(_safe_json_list(p.get("domains"))),
                    " ".join(s for r in p.get("roles", []) for s in _safe_json_list(r.get("required_skills"))),
                ])
                for p in candidate_projects
            ]
            semantic_scores = compute_tfidf_cosine(user_text, doc_texts)
        except Exception:
            mode = "DETERMINISTIC_FALLBACK"
            semantic_scores = [0.0] * len(candidate_projects)

    scored: list[dict] = []
    for idx, proj in enumerate(candidate_projects):
        open_roles = [r for r in proj.get("roles", []) if r.get("is_open") and r["vacancies_filled"] < r["vacancies_total"]]
        if not open_roles:
            continue

        req_skills_set = {}
        pref_schools = set()
        for r in open_roles:
            for s in _safe_json_list(r.get("required_skills")):
                req_skills_set[s.lower()] = s
            for sc in _safe_json_list(r.get("preferred_schools")):
                pref_schools.add(sc.upper())

        matched_keys = set(user_skills_map.keys()) & set(req_skills_set.keys())
        matched_skills = [req_skills_set[k] for k in sorted(matched_keys)]
        skill_ratio = (len(matched_keys) / max(1, len(req_skills_set))) if req_skills_set else 0.25

        school_match = bool(user_school and user_school in pref_schools)
        discipline_score = 1.0 if school_match else (0.45 if not pref_schools else 0.2)

        proj_hours = int(proj.get("weekly_commitment_hours") or 8)
        hours_diff = abs(user_hours - proj_hours)
        commitment_score = max(0.0, 1.0 - (hours_diff / 15.0))
        commitment_match = hours_diff <= 4

        category_match = proj.get("category") in user_pref_cats
        category_score = 1.0 if category_match else 0.3

        sem = semantic_scores[idx] if mode == "HYBRID_AI" else 0.0
        if mode == "HYBRID_AI":
            total_score = (
                0.40 * skill_ratio
                + 0.25 * sem
                + 0.15 * discipline_score
                + 0.12 * commitment_score
                + 0.08 * category_score
            )
        else:
            total_score = (
                0.55 * skill_ratio
                + 0.20 * discipline_score
                + 0.15 * commitment_score
                + 0.10 * category_score
            )

        explanation = _build_explanation(
            matched_skills=matched_skills,
            school_match=school_match,
            school_code=user_school,
            commitment_match=commitment_match,
            semantic_score=sem,
            category_match=category_match,
            mode=mode,
        )

        scored.append({
            "project_id": proj["id"],
            "title": proj["title"],
            "short_summary": proj["short_summary"],
            "category": proj["category"],
            "stage": proj["stage"],
            "endorsement_status": proj["endorsement_status"],
            "weekly_commitment_hours": proj_hours,
            "application_deadline": proj.get("application_deadline"),
            "match_score": round(total_score * 100, 1),
            "matched_skills": matched_skills,
            "open_roles_count": len(open_roles),
            "explanation": explanation,
            "engine_mode": mode,
        })

    scored.sort(key=lambda x: (-x["match_score"], x["project_id"]))
    return {"engine_mode": mode, "recommendations": scored[:limit]}


def recommend_candidates_for_role(
    role: dict,
    project: dict,
    candidate_users: list[dict],
    ai_enabled: bool = True,
    limit: int = 8,
) -> dict:
    """Recommends suitable verified students/researchers for a specific open project role."""
    req_skills = _safe_json_list(role.get("required_skills"))
    req_map = {s.lower(): s for s in req_skills}
    pref_schools = {s.upper() for s in _safe_json_list(role.get("preferred_schools"))}
    proj_hours = int(project.get("weekly_commitment_hours") or 8)

    role_text = " ".join([
        project.get("title", ""),
        role.get("title", ""),
        role.get("description", ""),
        " ".join(req_skills),
        " ".join(_safe_json_list(project.get("domains"))),
    ])

    mode = "HYBRID_AI" if ai_enabled else "DETERMINISTIC_FALLBACK"
    sem_scores = [0.0] * len(candidate_users)
    if ai_enabled and candidate_users:
        try:
            u_texts = [
                " ".join([
                    u.get("headline", ""),
                    u.get("bio", ""),
                    " ".join(u.get("skills", [])),
                    " ".join(_safe_json_list(u.get("research_interests"))),
                ])
                for u in candidate_users
            ]
            sem_scores = compute_tfidf_cosine(role_text, u_texts)
        except Exception:
            mode = "DETERMINISTIC_FALLBACK"

    results = []
    for i, u in enumerate(candidate_users):
        u_skills = {s.lower(): s for s in u.get("skills", [])}
        matched = [req_map[k] for k in sorted(set(req_map.keys()) & set(u_skills.keys()))]
        skill_ratio = len(matched) / max(1, len(req_map)) if req_map else 0.25
        u_school = (u.get("school_code") or "").upper()
        school_match = bool(u_school and u_school in pref_schools)
        u_hours = int(u.get("availability_hours_week") or 8)
        commit_match = abs(u_hours - proj_hours) <= 4
        sem = sem_scores[i] if mode == "HYBRID_AI" else 0.0

        score = (0.45 * skill_ratio + 0.25 * sem + 0.18 * (1.0 if school_match else 0.25) + 0.12 * (1.0 if commit_match else 0.4))
        reasons = []
        if matched:
            reasons.append(f"matches required skills ({', '.join(matched[:3])})")
        if school_match:
            reasons.append(f"brings {u_school} disciplinary expertise")
        if commit_match:
            reasons.append(f"available {u_hours} hrs/week")
        explanation = (
            f"Suggested because this candidate {', '.join(reasons)}."
            if reasons else "Suggested as an open-to-collaboration member with complementary background."
        )
        results.append({
            "user_id": u["id"],
            "full_name": u["full_name"],
            "school_code": u_school,
            "role": u["role"],
            "headline": u.get("headline", ""),
            "match_score": round(score * 100, 1),
            "matched_skills": matched,
            "explanation": explanation,
            "engine_mode": mode,
        })

    results.sort(key=lambda x: (-x["match_score"], x["user_id"]))
    return {"engine_mode": mode, "candidates": results[:limit]}


def analyze_missing_skills(project_roles: list[dict], current_member_skills: list[str]) -> dict:
    """Identifies skill gaps across a project's required roles vs current team members."""
    team_set = {s.lower() for s in current_member_skills}
    required_all: dict[str, str] = {}
    for r in project_roles:
        for s in _safe_json_list(r.get("required_skills")):
            required_all[s.lower()] = s
    covered = [v for k, v in sorted(required_all.items()) if k in team_set]
    missing = [v for k, v in sorted(required_all.items()) if k not in team_set]
    return {
        "required_count": len(required_all),
        "covered_skills": covered,
        "missing_skills": missing,
        "coverage_pct": round((len(covered) / max(1, len(required_all))) * 100, 1),
    }
