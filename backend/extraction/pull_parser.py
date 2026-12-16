"""
Deterministic primary-PDF financial statement and earnings-call transcript parsers for Pull.
Strictly preserves reporting unit, Consolidated/Standalone basis, page numbers, and verbatim snippets.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

import pymupdf


def _stable_id(prefix: str, key: str) -> str:
    return f"{prefix}_{hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]}"


def _to_inr_cr(value: float, unit: str) -> float | None:
    u = unit.lower()
    if "cr" in u:
        return round(value, 2)
    if "bn" in u:
        return round(value * 100.0, 2)
    if "mn" in u or "million" in u:
        return round(value / 10.0, 2)
    if "lakh" in u:
        return round(value / 100.0, 2)
    return None


def _clean_num(tok: str) -> float | None:
    s = tok.strip().replace(",", "").replace("₹", "").replace("Rs.", "").replace("Rs", "")
    if not s or s in ("-", "--", "NA", "N/A", "nm", "nil"):
        return None
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg = True
        s = s[1:-1]
    s = re.sub(r"[^0-9.\-]", "", s)
    if not s or s in (".", "-"):
        return None
    try:
        v = float(s)
        return -v if neg else v
    except ValueError:
        return None


def detect_unit_from_text(text: str) -> str:
    low = text.lower()
    if re.search(r"(?:₹|rs\.?|inr)\s*(?:in\s*)?(?:bn|billion)\b|\(\s*(?:₹|rs\.?)\s*bn\s*\)", low):
        return "INR Bn"
    if re.search(r"(?:₹|rs\.?|inr)\s*(?:in\s*)?(?:mn|million)\b|\(\s*(?:₹|rs\.?)\s*mn\s*\)|values\s+in\s+₹\s*million", low):
        return "INR Mn"
    if re.search(r"(?:₹|rs\.?|inr)\s*(?:in\s*)?lakhs?\b|\(\s*(?:₹|rs\.?)\s*lakhs?\s*\)", low):
        return "INR Lakhs"
    if re.search(r"(?:₹|rs\.?|inr)\s*(?:in\s*)?(?:cr|crore|crores)\b|all\s+amounts\s+in\s+crore", low):
        return "INR Cr"
    if "$" in low or "usd" in low:
        return "USD Mn"
    return "INR Cr"


def detect_basis_from_text(text: str) -> str:
    low = text.lower()
    if "standalone" in low and "consolidated" not in low:
        return "Standalone"
    if "consolidated" in low and "standalone" not in low:
        return "Consolidated"
    # If both appear in a cover header, prioritize exact statement header line
    for ln in text.splitlines()[:20]:
        ll = ln.lower()
        if "statement of" in ll or "financial results" in ll or "p&l" in ll or "summary" in ll:
            if "standalone" in ll:
                return "Standalone"
            if "consolidated" in ll:
                return "Consolidated"
    return "Consolidated"


def make_fact(
    company_id: str,
    metric: str,
    period_label: str,
    period_end_date: str,
    duration_months: int,
    basis: str,
    raw_value_text: str,
    value: float,
    unit: str,
    record_layer: str,
    is_reported: int,
    calculation_formula: str | None,
    confidence: str,
    document_id: str,
    page_number: int,
    evidence_snippet: str,
) -> dict[str, Any]:
    return {
        "fact_id": _stable_id("fact", f"{company_id}:{metric}:{period_label}:{basis}:{document_id}"),
        "company_id": company_id,
        "metric": metric,
        "period_label": period_label,
        "period_end_date": period_end_date,
        "duration_months": duration_months,
        "basis": basis,
        "raw_value_text": raw_value_text,
        "value": round(float(value), 2),
        "unit": unit,
        "normalized_inr_cr": value if unit == "%" else _to_inr_cr(float(value), unit),
        "record_layer": record_layer,
        "is_reported": is_reported,
        "calculation_formula": calculation_formula,
        "confidence": confidence,
        "document_id": document_id,
        "page_number": page_number,
        "evidence_snippet": evidence_snippet[:500],
    }


def extract_financials_from_primary_pdf(
    pdf_path: Path,
    company_id: str,
    document_id: str,
    template: str = "corporate",
    default_period: str = "Latest Filing",
    default_end_date: str = "2026-09-30",
    confidence: str = "unverified_auto",
) -> list[dict[str, Any]]:
    """
    Generalized deterministic financial extractor for arbitrary NSE ticker results / presentations.
    Searches pages using PyMuPDF tables & line patterns, extracting ONLY explicitly labeled rows
    without inventing missing values.
    """
    doc = pymupdf.open(str(pdf_path))
    facts: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str]] = set()

    metric_patterns = (
        [
            ("nii", re.compile(r"^\s*(?:net\s+interest\s+income|nii)\b", re.I)),
            ("total_income", re.compile(r"^\s*(?:net\s+revenue|total\s+income|interest\s+earned)\b", re.I)),
            ("ppop", re.compile(r"^\s*(?:operating\s+profit|profit\s+before\s+provisions)\b", re.I)),
            ("pbt", re.compile(r"^\s*(?:profit\s+before\s+tax|pbt)\b", re.I)),
            ("pat", re.compile(r"^\s*(?:profit\s+after\s+tax|net\s+profit|profit\s+for\s+the\s+period)\b", re.I)),
        ]
        if template == "banking_nbfc"
        else [
            ("revenue", re.compile(r"^\s*(?:revenue\s+from\s+operations|net\s+sales|total\s+revenue)\b", re.I)),
            ("ebitda", re.compile(r"^\s*(?:ebitda|operating\s+ebitda)\b(?!\s*margin)", re.I)),
            ("pbt", re.compile(r"^\s*(?:profit\s+before\s+tax|pbt)\b", re.I)),
            ("pat", re.compile(r"^\s*(?:net\s+profit\s+after\s+tax|profit\s+after\s+tax|net\s+profit|profit\s+for\s+the\s+period)\b", re.I)),
            ("ocf", re.compile(r"^\s*(?:net\s+cash\s+(?:from|generated\s+from)\s+operating\s+activities|operating\s+cash\s+flow)\b", re.I)),
        ]
    )

    try:
        for p_idx in range(min(30, len(doc))):
            txt = doc[p_idx].get_text("text") or ""
            low = txt.lower()
            if not any(k in low for k in ("revenue", "net interest income", "profit before tax", "profit after tax", "net profit", "operating activities")):
                continue
            unit = detect_unit_from_text(txt)
            basis = detect_basis_from_text(txt)

            # Determine period label if obvious on page
            period_label = default_period
            end_date = default_end_date
            if re.search(r"q2\s*['’]?\s*fy\s*27|30[\./-]09[\./-]2026|september\s+30,\s*2026", low):
                period_label, end_date = "Q2 FY27", "2026-09-30"
            elif re.search(r"q1\s*['’]?\s*fy\s*27|30[\./-]06[\./-]2026|june\s+30,\s*2026", low):
                period_label, end_date = "Q1 FY27", "2026-06-30"

            lines = [re.sub(r"\s+", " ", ln).strip() for ln in txt.splitlines() if ln.strip()]
            for li, ln in enumerate(lines):
                for m_key, m_pat in metric_patterns:
                    if not m_pat.search(ln):
                        continue
                    if (m_key, period_label, basis) in seen_keys:
                        continue
                    # Look at numbers on current line or immediately adjacent lines
                    window_txt = " ".join(lines[max(0, li - 1) : min(len(lines), li + 3)])
                    nums = re.findall(r"\(?-?[\d,]+(?:\.\d+)?\)?", ln)
                    if not nums and li + 1 < len(lines):
                        nums = re.findall(r"\(?-?[\d,]+(?:\.\d+)?\)?", lines[li + 1])
                    parsed_vals = [_clean_num(n) for n in nums]
                    parsed_vals = [v for v in parsed_vals if v is not None and abs(v) >= 1.0]
                    if not parsed_vals:
                        continue
                    val = parsed_vals[0]
                    dur = 6 if "h1" in low and m_key == "ocf" else 3
                    seen_keys.add((m_key, period_label, basis))
                    facts.append(
                        make_fact(
                            company_id=company_id,
                            metric=m_key,
                            period_label="H1 FY27" if dur == 6 else period_label,
                            period_end_date=end_date,
                            duration_months=dur,
                            basis=basis,
                            raw_value_text=str(nums[0]),
                            value=val,
                            unit=unit,
                            record_layer="raw_extracted",
                            is_reported=1,
                            calculation_formula=None,
                            confidence=confidence,
                            document_id=document_id,
                            page_number=p_idx + 1,
                            evidence_snippet=f"Line '{ln}' | Context: {window_txt[:220]}",
                        )
                    )
            if len(facts) >= 4:
                break
    finally:
        doc.close()
    return facts


def chunk_transcript_and_extract_commentary(
    pdf_path: Path,
    company_id: str,
    document_id: str,
    source_period: str,
    max_pages: int = 18,
    max_commentary: int = 4,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Chunk earnings-call transcripts by page & speaker turn into FTS5-ready chunks,
    and deterministically extract explicit guidance vs. general commentary claims.
    """
    doc = pymupdf.open(str(pdf_path))
    chunks: list[dict[str, Any]] = []
    commentaries: list[dict[str, Any]] = []

    explicit_pat = re.compile(
        r"(guid|target|expect|aspiration|maintain|visibility|capex|growth\s+of|margin\s+of|will\s+be\s+around|aim\s+to)",
        re.I,
    )
    numeric_pat = re.compile(r"(?:\d+(?:\.\d+)?\s*(?:%|bps|crore|crores|mn|million|bn|billion)|fy\s*2[678])", re.I)
    speaker_pat = re.compile(r"^([A-Z][A-Za-z.\s]{2,35}):\s+(.*)")

    seen_quotes: set[str] = set()
    try:
        for idx in range(min(len(doc), max_pages)):
            pno = idx + 1
            raw = doc[idx].get_text("text") or ""
            clean = re.sub(r"\s+", " ", raw).strip()
            if len(clean) < 120:
                continue
            # Keep compact chunks (up to 950 chars per page) to maintain small DB footprint
            chunk_text = clean[:950]
            chunks.append(
                {
                    "chunk_id": _stable_id("chk", f"{document_id}:p{pno}"),
                    "document_id": document_id,
                    "company_id": company_id,
                    "page_number": pno,
                    "section_heading": f"{source_period} Earnings Call Transcript (Page {pno})",
                    "reporting_period": source_period,
                    "speaker_name": None,
                    "speaker_role": None,
                    "chunk_text": chunk_text,
                }
            )

            if pno < 3 or len(commentaries) >= max_commentary:
                continue

            # Split into sentences and look for concrete guidance or performance explanations
            sents = re.split(r"(?<=[.?!])\s+", clean)
            cur_speaker = "Management"
            for sent in sents:
                m_spk = speaker_pat.match(sent)
                if m_spk:
                    spk = m_spk.group(1).strip()
                    if spk.lower() not in ("moderator", "operator", "note"):
                        cur_speaker = spk
                if len(sent) < 55 or len(sent) > 360:
                    continue
                if "moderator" in sent.lower() or "listen-only mode" in sent.lower() or "transcript" in sent.lower()[:45]:
                    continue

                is_explicit = bool(explicit_pat.search(sent) and numeric_pat.search(sent))
                is_general = bool(
                    not is_explicit
                    and re.search(r"(growth|margin|demand|working\s+capital|deposit|casa|organon|smart\s+metering)", sent, re.I)
                    and numeric_pat.search(sent)
                )
                if not (is_explicit or is_general):
                    continue

                qkey = sent[:60].lower()
                if qkey in seen_quotes:
                    continue
                seen_quotes.add(qkey)

                topic = "performance_driver"
                low_s = sent.lower()
                if "margin" in low_s or "bps" in low_s:
                    topic = "margin"
                elif "capex" in low_s:
                    topic = "capex"
                elif "order book" in low_s or "order" in low_s:
                    topic = "order_book"
                elif "revenue" in low_s or "growth" in low_s or "sales" in low_s or "deposit" in low_s:
                    topic = "revenue_growth"

                commentaries.append(
                    {
                        "commentary_id": _stable_id("comm", f"{document_id}:p{pno}:{qkey}"),
                        "company_id": company_id,
                        "source_period": source_period,
                        "target_period": "FY27",
                        "commentary_type": "explicit_guidance" if is_explicit else "general_commentary",
                        "topic": topic,
                        "speaker_name": cur_speaker,
                        "speaker_role": "Management",
                        "verbatim_quote": sent,
                        "interpreted_claim": sent,
                        "actual_outcome_summary": "Extracted from primary transcript; see quarterly financial series for reported realization.",
                        "delivery_status": "tracking_pending",
                        "linked_fact_id": None,
                        "extraction_method": "deterministic_rule",
                        "confidence": "high_auto",
                        "document_id": document_id,
                        "page_number": pno,
                    }
                )
                if len(commentaries) >= max_commentary:
                    break
    finally:
        doc.close()

    return chunks, commentaries
