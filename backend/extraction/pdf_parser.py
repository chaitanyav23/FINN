"""Deterministic primary-PDF parser using PyMuPDF for SEBI Reg 30 filings, tables, and transcripts."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pymupdf


def extract_pdf_pages(pdf_path: Path, max_pages: int | None = None) -> list[dict[str, Any]]:
    """Extract clean page-indexed text from a primary PDF using PyMuPDF."""
    doc = pymupdf.open(str(pdf_path))
    pages: list[dict[str, Any]] = []
    limit = min(len(doc), max_pages) if max_pages else len(doc)
    for idx in range(limit):
        txt = doc[idx].get_text("text") or ""
        pages.append({"page_number": idx + 1, "text": txt})
    total_pages = len(doc)
    doc.close()
    return [{"total_pages": total_pages, **p} for p in pages]


def extract_factual_summary(pages: list[dict[str, Any]], fallback_subject: str) -> str:
    """
    Build a concise 1-2 sentence factual summary strictly from primary PDF body prose
    (skipping exchange address blocks, headers, and letterheads).
    """
    if not pages:
        return fallback_subject

    full = "\n".join(p["text"] for p in pages[:2])
    # Jump past "Dear Sir/Madam" or "Sub:" / "Subject:" if present on page 1
    m_body = re.search(r"(?:Dear\s+Sir(?:\s*/\s*Madam)?[,.]?|Sub(?:ject)?\s*:\s*)", full, re.I)
    sliced = full[m_body.start() :] if m_body else full
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in sliced.splitlines() if ln.strip()]

    skip_anywhere = re.compile(
        r"(regd\.?\s*office|registered\s+office|corporate\s+office|cin\s*:|telefax|"
        r"kala\s+ghoda|phiroze\s+jeejeebhoy|dalal\s+street|bandra[- ]kurla|"
        r"senapati\s+bapat|nariman\s+point|ballard\s+estate|maker\s+chambers|"
        r"email\s*:|website\s*:|www\.|@|mumbai\s*[-–]\s*400|bengaluru\s*[-–]\s*560|"
        r"tel\s*[:.]|fax\s*[:.]|ph\s*[:.]|^\+?\d[\d\s\-()]{7,}|^dear\s+sir|"
        r"^bse\s+limited|^national\s+stock\s+exchange|^listing\s+department|^dept\.?\s+of\s+corporate)",
        re.I,
    )
    meaningful: list[str] = []
    for ln in lines:
        if len(ln) < 25 or skip_anywhere.search(ln):
            continue
        if ln.lower().startswith(("ref:", "ref.", "scrip code", "nse symbol", "bse scrip")):
            continue
        # Strip leading "Sub:" label cleanly
        ln_clean = re.sub(r"^(?:Sub(?:ject)?\s*:\s*)", "", ln, flags=re.I).strip()
        if ln_clean:
            meaningful.append(ln_clean)
        if sum(len(x) for x in meaningful) > 260:
            break

    if not meaningful:
        return fallback_subject

    joined = re.sub(r"\s+", " ", " ".join(meaningful)).strip()
    if len(joined) > 250:
        cut = joined[:247].rsplit(" ", 1)[0]
        return f"{cut}..."
    return joined


def extract_reg30_management_events(
    pages: list[dict[str, Any]],
    raw_subject: str,
    event_category: str,
    pdf_path: Path | None = None,
) -> list[dict[str, Any]]:
    """
    Deterministically extract executive names, DINs, roles, effective dates,
    and Annexure career bios from SEBI Reg 30 leadership/directorate PDFs.
    """
    if not pages:
        return []

    full_text = "\n".join(p["text"] for p in pages)
    extracted: list[dict[str, Any]] = []

    # Pattern A: HDFC Bank / multi-director SEBI Annexure style with DIN
    pat_din = re.compile(
        r"(Appointment|Re-?appointment|Resignation|Cessation)\s+of\s+"
        r"(?:Mr\.?|Mrs\.?|Ms\.?|Dr\.?|Shri|Smt\.?)\s+([A-Z][A-Za-z.\s]{2,45}?)\s*"
        r"\(\s*DIN\s*[:\-]?\s*(\d{8})\s*\)\s+as\s+(?:an?\s+)?([^\n.]{5,90}?)"
        r"(?:\s+of\s+the\s+(?:Bank|Company))?(?:\s+for\s+a\s+period[^.]{0,60})?"
        r"(?:\s+with\s+effect\s+from\s+([A-Za-z0-9,\s]{4,28}))?[.,]",
        re.I,
    )

    seen_names: set[str] = set()
    for m in pat_din.finditer(full_text):
        action = m.group(1).lower()
        name = " ".join(m.group(2).split())
        din = m.group(3)
        role = " ".join(m.group(4).split()).strip(" ,.-")
        eff_date = " ".join(m.group(5).split()).strip(" ,.") if m.group(5) else None
        if name.lower() in seen_names:
            continue
        seen_names.add(name.lower())

        bio_snippet = None
        bio_page = 1
        last_name = name.split()[-1]
        for p in pages:
            ptxt = p["text"]
            m_prof = re.search(rf"PROFILE\s*[—\-–:]\s*[^\n]*{re.escape(last_name)}[^\n]*", ptxt, re.I)
            if m_prof:
                tail = re.sub(r"\s+", " ", ptxt[m_prof.end() :]).strip()
                bio_snippet = tail[:1750]
                bio_page = p["page_number"]
                break
        if not bio_snippet:
            snippet_tail = " ".join(full_text[m.end() : m.end() + 750].split())
            if len(snippet_tail) > 60 and not snippet_tail.lower().startswith("the board of directors"):
                bio_snippet = snippet_tail[:600]

        extracted.append(
            {
                "event_type": "executive_resignation" if "resign" in action or "cessat" in action else "executive_appointment",
                "person_name_raw": name,
                "person_din": din,
                "role_title": role[:100],
                "effective_date": eff_date,
                "extracted_bio_snippet": bio_snippet,
                "page_number": bio_page,
                "extraction_method": "deterministic_rule",
            }
        )

    if extracted:
        return extracted

    # Pattern B: Resignation / cessation prose (e.g. Sun Pharma)
    pat_resign = re.compile(
        r"(?:Mr\.?|Mrs\.?|Ms\.?|Dr\.?|Shri|Smt\.?)\s+([A-Z][A-Za-z.\s]{2,45}?),\s*"
        r"([^,\n]{4,80}?),\s*(?:a\s+Senior\s+Management[^,]*,\s*)?"
        r"(?:ceased\s+to\s+be\s+in\s+the\s+services|has\s+resigned|resigned)",
        re.I,
    )
    m_res = pat_resign.search(full_text)
    if m_res:
        name = " ".join(m_res.group(1).split())
        role = " ".join(m_res.group(2).split())
        m_date = re.search(
            r"on\s+(\d{1,2}\s+[A-Za-z]+\s+\d{4}|\d{2}[./-]\d{2}[./-]\d{4})",
            full_text[m_res.start() : m_res.end() + 180],
            re.I,
        )
        extracted.append(
            {
                "event_type": "executive_resignation",
                "person_name_raw": name,
                "person_din": None,
                "role_title": role,
                "effective_date": m_date.group(1) if m_date else None,
                "extracted_bio_snippet": None,
                "page_number": 1,
                "extraction_method": "deterministic_rule",
            }
        )
        return extracted

    # Pattern C: Tabular Senior Management disclosures via PyMuPDF find_tables() (handles wrapped cells like HAL)
    if pdf_path is not None and pdf_path.exists():
        doc = pymupdf.open(str(pdf_path))
        try:
            for p_idx in range(min(2, len(doc))):
                tabs = doc[p_idx].find_tables()
                for tab in tabs.tables:
                    rows = tab.extract()
                    if not rows or len(rows) < 2:
                        continue
                    header = " ".join(str(c or "") for c in rows[0]).lower()
                    if "name" in header and ("designation" in header or "reason" in header or "date" in header):
                        for row in rows[1:]:
                            cells = [" ".join(str(c or "").split()) for c in row]
                            if len(cells) >= 4:
                                raw_nm = cells[1] if cells[0].isdigit() else cells[0]
                                clean_nm = re.sub(r"^(?:Shri|Smt\.?|Mr\.?|Mrs\.?|Ms\.?|Dr\.?)\s+", "", raw_nm, flags=re.I).strip()
                                role = cells[2] if cells[0].isdigit() else cells[1]
                                dt = cells[3] if len(cells) > 3 else None
                                reason = cells[4].lower() if len(cells) > 4 else ""
                                if clean_nm and len(clean_nm) >= 3:
                                    extracted.append(
                                        {
                                            "event_type": "executive_resignation" if any(k in reason for k in ("resign", "cessat")) else "executive_appointment",
                                            "person_name_raw": clean_nm,
                                            "person_din": None,
                                            "role_title": role[:100],
                                            "effective_date": dt,
                                            "extracted_bio_snippet": None,
                                            "page_number": p_idx + 1,
                                            "extraction_method": "deterministic_rule",
                                        }
                                    )
        finally:
            doc.close()
        if extracted:
            return extracted

    # Pattern D: General appointment mention in text (e.g., Postal Ballot / Directorate)
    if event_category in ("kmp_appointment_resignation", "management_change"):
        names_found = re.findall(
            r"(?:Appointment|Re-?appointment|Resignation)\s+of\s+(?:Mr\.?|Mrs\.?|Ms\.?|Dr\.?|Shri|Smt\.?)\s+([A-Z][A-Za-z.\s]{3,40}?)(?:\s*\(|\s+as\s+|\s*,|\s*\n)",
            full_text,
        )
        for nm in names_found[:4]:
            clean_nm = " ".join(nm.split())
            if clean_nm.lower() in seen_names:
                continue
            seen_names.add(clean_nm.lower())
            extracted.append(
                {
                    "event_type": "executive_resignation" if "resign" in raw_subject.lower() else "executive_appointment",
                    "person_name_raw": clean_nm,
                    "person_din": None,
                    "role_title": "Director / KMP (per Reg 30 filing)",
                    "effective_date": None,
                    "extracted_bio_snippet": None,
                    "page_number": 1,
                    "extraction_method": "deterministic_rule",
                }
            )

    return extracted
