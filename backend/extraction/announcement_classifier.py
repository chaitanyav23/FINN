"""Deterministic SEBI LODR Regulation 30 announcement classifier and materiality engine."""
from __future__ import annotations

import hashlib
import re
from typing import Any

EVENT_CATEGORIES = (
    "financial_results",
    "mna_acquisitions",
    "management_change",
    "kmp_appointment_resignation",
    "fundraising",
    "major_capex",
    "litigation_regulatory",
    "board_meeting",
    "investor_meeting",
    "routine_admin",
)


def make_dedup_fingerprint(company_id: str, published_date: str, url_or_subject: str) -> str:
    """Create deterministic SHA-256 fingerprint for idempotent filing deduplication."""
    clean = url_or_subject.split("#")[0].strip().lower()
    raw = f"{company_id.upper()}::{published_date}::{clean}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def extract_deal_value_cr(text: str) -> float | None:
    """Extract largest monetary amount expressed in INR Crores from primary PDF text."""
    patterns = [
        r"(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d+)?)\s*(?:crore|crores|cr\.?)\b",
        r"([\d,]+(?:\.\d+)?)\s*(?:crore|crores)\b",
    ]
    found: list[float] = []
    for pat in patterns:
        for m in re.finditer(pat, text, re.I):
            try:
                val = float(m.group(1).replace(",", ""))
                if 0.01 <= val <= 500000:
                    found.append(val)
            except ValueError:
                continue
    return max(found) if found else None


def classify_announcement(raw_subject: str, pdf_text: str = "") -> dict[str, Any]:
    """
    Deterministically classify an Indian exchange announcement into one of 10 normalized
    categories, assign materiality priority (CRITICAL / HIGH / MEDIUM / ROUTINE),
    and produce an auditable explanation referencing matched SEBI Reg 30 triggers.
    """
    subj = " ".join(raw_subject.split())
    subj_low = subj.lower()
    body_sample = " ".join(pdf_text[:3500].split()).lower()
    combined = f"{subj_low} {body_sample}"

    deal_cr = extract_deal_value_cr(f"{subj} {pdf_text[:5000]}")

    # 1. Newspaper publication / compliance routine notice (check early so 'results newspaper ad' collapses)
    if re.search(r"newspaper\s+publication|newspaper\s+adv|copy\s+of\s+newspaper|trading\s+window|loss\s+of\s+share|duplicate\s+share|reaffirm.*credit\s+rating|credit\s+rating", subj_low):
        return {
            "event_category": "routine_admin",
            "priority": "ROUTINE",
            "materiality_score": 15,
            "is_routine": 1,
            "deal_value_inr_cr": deal_cr,
            "materiality_explanation": (
                f"Collapsed as routine compliance/administrative filing under Reg 47 / Reg 30 ({subj[:70]})."
            ),
        }

    # 2. KMP / Board / Director Appointments & Resignations
    if re.search(r"change\s+in\s+directorate|resignation\s+of\s+director|appointment\s+of.*director|chief\s+financial\s+officer|cfo|ceo|managing\s+director|key\s+managerial|statutory\s+auditor", combined) and (
        re.search(r"director|ceo|cfo|kmp|key\s+managerial|auditor|resign|cessation|appoint", subj_low)
        or re.search(r"ceased\s+to\s+be\s+in\s+the\s+services|appointment\s+of\s+independent\s+director|chief\s+executive|chief\s+financial", body_sample)
    ):
        is_c_suite_or_board = bool(
            re.search(r"chief\s+financial|cfo|ceo|managing\s+director|independent\s+director|directorate|resign|cessation|auditor", combined)
        )
        priority = "CRITICAL" if re.search(r"ceo|cfo|managing\s+director|directorate|independent\s+director|resign", combined) else "HIGH"
        return {
            "event_category": "kmp_appointment_resignation",
            "priority": priority,
            "materiality_score": 95 if priority == "CRITICAL" else 82,
            "is_routine": 0,
            "deal_value_inr_cr": deal_cr,
            "materiality_explanation": (
                "SEBI Reg 30 Para A Clause 7 trigger: Board / KMP / Senior Leadership appointment or cessation impacts governance and operational execution."
                if is_c_suite_or_board
                else "SEBI Reg 30 leadership disclosure flagged for executive continuity check."
            ),
        }

    # 3. Senior Management changes / transfers
    if re.search(r"change\s+in\s+management|senior\s+management", subj_low):
        is_transfer = "transfer" in body_sample and "appointment" not in body_sample and "resign" not in body_sample
        return {
            "event_category": "management_change",
            "priority": "MEDIUM" if is_transfer else "HIGH",
            "materiality_score": 58 if is_transfer else 80,
            "is_routine": 0,
            "deal_value_inr_cr": deal_cr,
            "materiality_explanation": (
                "SEBI Reg 30 Senior Management internal transfer — moderate priority vs. external KMP hire/exit."
                if is_transfer
                else "SEBI Reg 30 Senior Management change impacting divisional leadership."
            ),
        }

    # 4. M&A / Scheme of Arrangement / Strategic Combination / Acquisitions
    if re.search(r"acquisition|amalgamation|scheme\s+of\s+arrangement|merger|strategic\s+combination|divest|stake\s+sale", subj_low) or (
        "organon" in body_sample or "scheme of arrangement" in body_sample
    ):
        # Distinguish pure capex land purchase vs M&A
        if re.search(r"land|acres|sq\.?\s*ft|build\s+\d+[- ]bed|plant|expansion", body_sample) and not re.search(r"shares|equity|amalgam|merger|organon|infotech", body_sample):
            return {
                "event_category": "major_capex",
                "priority": "HIGH",
                "materiality_score": 80,
                "is_routine": 0,
                "deal_value_inr_cr": deal_cr,
                "materiality_explanation": (
                    f"SEBI Reg 30 capital expenditure / capacity addition disclosure"
                    + (f" (~Rs {deal_cr:,.2f} Cr outlay)." if deal_cr else ".")
                ),
            }
        return {
            "event_category": "mna_acquisitions",
            "priority": "CRITICAL",
            "materiality_score": 94,
            "is_routine": 0,
            "deal_value_inr_cr": deal_cr,
            "materiality_explanation": (
                "SEBI Reg 30 Clause 1 / Scheme trigger: M&A, subsidiary restructuring, or strategic equity transaction alters capital allocation and business scope."
            ),
        }

    # 5. Fundraising (QIP / Preferential / NCD / Debt / Stock Split)
    if re.search(r"fund\s*rais|qip|qualified\s+institutional|preferential\s+issue|rights\s+issue|debenture|sub-?division|stock\s+split", combined):
        return {
            "event_category": "fundraising",
            "priority": "HIGH",
            "materiality_score": 84,
            "is_routine": 0,
            "deal_value_inr_cr": deal_cr,
            "materiality_explanation": (
                f"Capital structure / equity dilution or sub-division event"
                + (f" (referenced size: Rs {deal_cr:,.2f} Cr)." if deal_cr else " under SEBI Reg 30.")
            ),
        }

    # 6. Financial Results (quarterly / half-year / annual)
    if re.search(r"financial\s+results|unaudited.*results|audited.*results|outcome\s+of\s+board\s+meeting", subj_low) and re.search(
        r"quarter|half\s+year|financial\s+results|revenue|profit", combined
    ):
        return {
            "event_category": "financial_results",
            "priority": "CRITICAL",
            "materiality_score": 92,
            "is_routine": 0,
            "deal_value_inr_cr": deal_cr,
            "materiality_explanation": "SEBI Reg 33 primary earnings disclosure: triggers QoQ/YoY and Narrative vs. Numbers verification.",
        }

    # 7. Major Capex / Commercial Order Wins
    if re.search(r"bagging|receiving\s+of\s+order|awarding\s+of\s+order|capex|capital\s+expenditure|commissioning|new\s+plant", combined):
        priority = "HIGH" if (deal_cr and deal_cr >= 50) else "MEDIUM"
        return {
            "event_category": "major_capex",
            "priority": priority,
            "materiality_score": 78 if priority == "HIGH" else 62,
            "is_routine": 0,
            "deal_value_inr_cr": deal_cr,
            "materiality_explanation": (
                f"SEBI Reg 30 Clause 4 order/capex disclosure"
                + (f" (Rs {deal_cr:,.2f} Cr contract/capex)." if deal_cr else " impacting revenue visibility.")
            ),
        }

    # 8. Litigation / Regulatory Penalties / Tax Orders
    if re.search(r"penalty|penalties|customs|gst\s+order|department\s+of\s+telecommunications|litigation|adjudication|show\s+cause|fine\s+imposed|demand\s+order", combined):
        is_large = bool(deal_cr and deal_cr >= 1.0)
        return {
            "event_category": "litigation_regulatory",
            "priority": "HIGH" if is_large else "MEDIUM",
            "materiality_score": 74 if is_large else 55,
            "is_routine": 0,
            "deal_value_inr_cr": deal_cr,
            "materiality_explanation": (
                f"SEBI Reg 30 Para B Clause 8 regulatory/tax action"
                + (f" (Rs {deal_cr:,.2f} Cr financial impact)." if deal_cr else " — monitor for compliance pattern or appeal outcome.")
            ),
        }

    # 9. Investor Meetings / Concall Transcripts / Presentations
    if re.search(r"transcript|investor\s+presentation|analyst\s*/\s*investor|earnings\s+call|investor\s+meet|audio\s+recording", subj_low):
        has_transcript = "transcript" in subj_low or "presentation" in subj_low
        return {
            "event_category": "investor_meeting",
            "priority": "HIGH" if has_transcript else "MEDIUM",
            "materiality_score": 76 if has_transcript else 48,
            "is_routine": 0 if has_transcript else 1,
            "deal_value_inr_cr": deal_cr,
            "materiality_explanation": (
                "Primary management commentary / transcript filed under Reg 30 — feeds Pull Narrative vs. Numbers."
                if has_transcript
                else "Routine investor meeting intimation/audio pointer."
            ),
        }

    # 10. Board Meeting Intimations
    if re.search(r"board\s+meeting", subj_low):
        is_results_bm = bool(re.search(r"financial\s+results|dividend|q[1-4]|quarter", body_sample))
        return {
            "event_category": "board_meeting",
            "priority": "MEDIUM" if is_results_bm else "ROUTINE",
            "materiality_score": 52 if is_results_bm else 25,
            "is_routine": 0 if is_results_bm else 1,
            "deal_value_inr_cr": deal_cr,
            "materiality_explanation": (
                "Upcoming board meeting scheduled to approve quarterly financial results."
                if is_results_bm
                else "Standard procedural board meeting notice."
            ),
        }

    # 11. Press releases / generic updates / postal ballot notices -> check if material inside PDF
    if re.search(r"press\s+release|study\s+finds|launches|selected\s+by|updates\s*$|postal\s+ballot", subj_low):
        if re.search(r"deny|denies|clarification|md\s*&\s*ceo", body_sample):
            return {
                "event_category": "management_change",
                "priority": "HIGH",
                "materiality_score": 75,
                "is_routine": 0,
                "deal_value_inr_cr": deal_cr,
                "materiality_explanation": "Exchange clarification regarding key leadership rumor/media report.",
            }
        return {
            "event_category": "routine_admin",
            "priority": "ROUTINE",
            "materiality_score": 20,
            "is_routine": 1,
            "deal_value_inr_cr": deal_cr,
            "materiality_explanation": f"Collapsed as routine commercial PR or procedural notice ({subj[:70]}).",
        }

    return {
        "event_category": "routine_admin",
        "priority": "ROUTINE",
        "materiality_score": 22,
        "is_routine": 1,
        "deal_value_inr_cr": deal_cr,
        "materiality_explanation": "General corporate update with no detected Reg 30 material financial/leadership trigger.",
    }
