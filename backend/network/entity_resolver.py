"""
Multi-attribute entity resolution preventing false merges on fuzzy name similarity alone.
Produces exact / probable / ambiguous / rejected decisions with explicit reasons.
"""
from __future__ import annotations

import re
from typing import Any

from rapidfuzz import fuzz

ORG_ALIASES: dict[str, str] = {
    "state bank of india": "state bank of india",
    "sbi": "state bank of india",
    "sbi capital markets": "state bank of india",
    "world bank": "world bank",
    "world bank group": "world bank",
    "ifc world bank": "world bank",
    "central depository services": "cdsl",
    "central depository services (india) limited": "cdsl",
    "cdsl": "cdsl",
    "indian bank": "indian bank",
    "bank of baroda": "bank of baroda",
    "bob": "bank of baroda",
    "allahabad bank": "allahabad bank",
    "khaitan & co": "khaitan & co",
    "khaitan & co llp": "khaitan & co",
    "syrma sgs": "syrma sgs",
    "syrma sgs technology": "syrma sgs",
    "syrma sgs technology limited": "syrma sgs",
    "hdfc bank": "hdfc bank",
    "hdfc bank limited": "hdfc bank",
    "sun pharma": "sun pharma",
    "sun pharmaceutical industries": "sun pharma",
    "sun pharmaceutical industries limited": "sun pharma",
    "kaynes technology": "kaynes technology",
    "kaynes technology india limited": "kaynes technology",
    "dixon technologies": "dixon technologies",
    "max financial services": "max financial",
    "max financial": "max financial",
    "cipla": "cipla",
    "cipla limited": "cipla",
    "dr. reddy's laboratories": "dr reddys",
    "dr reddys": "dr reddys",
    "tata consultancy services": "tcs",
    "tcs": "tcs",
    "infosys": "infosys",
    "hcl technologies": "hcltech",
    "hcltech": "hcltech",
}


def normalize_person_name(name: str) -> str:
    cleaned = re.sub(r"^(?:mr\.?|mrs\.?|ms\.?|dr\.?|shri|smt\.?)\s+", "", (name or "").strip(), flags=re.I)
    cleaned = re.sub(r"[^a-zA-Z\s]", " ", cleaned)
    return " ".join(cleaned.lower().split())


def canonicalize_org(org: str) -> str:
    clean = re.sub(r"\s+", " ", re.sub(r"[.,()]", " ", (org or "").lower())).strip()
    for alias, canon in ORG_ALIASES.items():
        if alias == clean or alias in clean:
            return canon
    return clean


def _parse_schools(alma_mater: str | None) -> set[str]:
    if not alma_mater:
        return set()
    parts = [p.strip().lower() for p in re.split(r"[;|,]", alma_mater) if p.strip()]
    normalized: set[str] = set()
    for p in parts:
        if "delhi school of economics" in p or p == "dse":
            normalized.add("delhi school of economics")
        elif "lady shri ram" in p or p == "lsr":
            normalized.add("lady shri ram college")
        elif "jesus college" in p or "cambridge" in p:
            normalized.add("jesus college cambridge")
        elif "hans raj" in p or "hansraj" in p:
            normalized.add("hans raj college")
        elif "iim ahmedabad" in p:
            normalized.add("iim ahmedabad")
        elif "iim bangalore" in p:
            normalized.add("iim bangalore")
        elif "iit" in p:
            normalized.add(p)
        else:
            normalized.add(p)
    return normalized


def _intervals_overlap(s1: int | None, e1: int | None, s2: int | None, e2: int | None) -> bool:
    if s1 is None or s2 is None:
        return False
    end1 = e1 if e1 is not None else 2026
    end2 = e2 if e2 is not None else 2026
    return max(s1, s2) <= min(end1, end2)


def score_candidate_match(
    entity_a: dict[str, Any],
    emp_a: list[dict[str, Any]],
    entity_b: dict[str, Any],
    emp_b: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Evaluate match strength between a target person (e.g. filing executive) and a network contact/entity.
    Strictly enforces multi-attribute validation: fuzzy name similarity alone NEVER produces exact/probable.
    """
    name_a = normalize_person_name(entity_a.get("canonical_name", ""))
    name_b = normalize_person_name(entity_b.get("canonical_name", ""))
    name_sim = round(
        float(max(fuzz.token_sort_ratio(name_a, name_b), fuzz.ratio(name_a, name_b))),
        1,
    )

    din_a = (entity_a.get("din") or "").strip()
    din_b = (entity_b.get("din") or "").strip()
    id_match = 1 if (din_a and din_b and din_a == din_b) else 0

    orgs_a = {canonicalize_org(e["organization_name"]): e for e in emp_a if e.get("organization_name")}
    orgs_b = {canonicalize_org(e["organization_name"]): e for e in emp_b if e.get("organization_name")}
    if entity_a.get("current_organization"):
        orgs_a.setdefault(canonicalize_org(entity_a["current_organization"]), {"start_year": 2024, "end_year": 2026})
    if entity_b.get("current_organization"):
        orgs_b.setdefault(canonicalize_org(entity_b["current_organization"]), {"start_year": 2024, "end_year": 2026})

    shared_orgs = set(orgs_a.keys()) & set(orgs_b.keys())
    org_match = 1 if shared_orgs else 0

    tenure_overlap = 0
    matched_org_labels: list[str] = []
    for org_key in sorted(shared_orgs):
        ea = orgs_a[org_key]
        eb = orgs_b[org_key]
        matched_org_labels.append(org_key.title())
        if _intervals_overlap(ea.get("start_year"), ea.get("end_year"), eb.get("start_year"), eb.get("end_year")):
            tenure_overlap = 1

    edu_a = _parse_schools(entity_a.get("alma_mater"))
    edu_b = _parse_schools(entity_b.get("alma_mater"))
    shared_edu = edu_a & edu_b
    edu_match = 1 if shared_edu else 0

    # Composite score (0.0 to 1.0)
    composite = round(
        min(
            1.0,
            (name_sim / 100.0) * 0.40
            + id_match * 0.35
            + org_match * 0.25
            + tenure_overlap * 0.20
            + edu_match * 0.15,
        ),
        3,
    )

    # Decision matrix
    if id_match == 1:
        decision = "exact"
        reason = f"Exact DIN match ({din_a}) verified across primary disclosure."
    elif name_sim >= 93 and org_match == 1 and tenure_overlap == 1:
        decision = "exact"
        reason = f"Name ({name_sim:.0f}%), shared organization ({', '.join(matched_org_labels)}), and overlapping tenure all confirm identity."
    elif name_sim >= 88 and (org_match == 1 or edu_match == 1):
        signals = []
        if org_match:
            signals.append(f"shared employer ({', '.join(matched_org_labels)})")
        if edu_match:
            signals.append(f"shared alma mater ({', '.join(s.title() for s in sorted(shared_edu))})")
        decision = "probable"
        reason = f"Strong name similarity ({name_sim:.0f}%) corroborated by {' and '.join(signals)}."
    elif name_sim >= 82 and org_match == 0 and edu_match == 0:
        # Distinguish incomplete/unverified sector info (ambiguous) vs explicit contradicting history (rejected)
        has_dates = any(e.get("start_year") is not None for e in emp_b)
        same_sector_hint = bool(
            entity_a.get("sector_tags")
            and entity_b.get("sector_tags")
            and (set(entity_a["sector_tags"].lower().split(",")) & set(entity_b["sector_tags"].lower().split(",")))
        )
        if not has_dates or same_sector_hint:
            decision = "ambiguous"
            reason = (
                f"Ambiguous name similarity ({name_sim:.0f}%) with missing tenure dates or unverified employer overlap; held back from auto-merging."
            )
        else:
            decision = "rejected"
            reason = (
                f"Rejected collision despite {name_sim:.0f}% name similarity: zero DIN, employer, tenure, or alma mater overlap across distinct career histories."
            )
    else:
        decision = "rejected"
        reason = f"Rejected: insufficient multi-attribute evidence (name {name_sim:.0f}%, org={org_match}, edu={edu_match})."

    return {
        "name_similarity": name_sim,
        "employer_match": org_match,
        "tenure_overlap": tenure_overlap,
        "identifier_match": id_match,
        "education_match": edu_match,
        "composite_score": composite,
        "resolution_decision": decision,
        "decision_reason": reason,
        "shared_orgs": matched_org_labels,
        "shared_education": sorted(shared_edu),
    }
