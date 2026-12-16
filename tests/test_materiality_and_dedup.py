"""Tests for SEBI Reg 30 10-category classification, routine collapse, and SHA-256 deduplication."""
from backend.extraction.announcement_classifier import classify_announcement, make_dedup_fingerprint


def test_all_major_sebi_categories_and_routine_collapse():
    c1 = classify_announcement("Announcement under Regulation 30 (LODR)-Change in Directorate", "Appointment of Mrs. Anshula Kant (DIN: 06998644) as Independent Director.")
    assert c1["event_category"] == "kmp_appointment_resignation"
    assert c1["priority"] == "CRITICAL"
    assert c1["is_routine"] == 0

    c2 = classify_announcement("Completion Of Acquisition Of Organon & Co.")
    assert c2["event_category"] == "mna_acquisitions"
    assert c2["priority"] == "CRITICAL"
    assert c2["is_routine"] == 0

    c3 = classify_announcement("Shareholder Meeting / Postal Ballot-Scrutinizer's Report", "Special resolution passed for Rs 5,000 crore QIP fund raising.")
    assert c3["event_category"] == "fundraising"
    assert c3["is_routine"] == 0

    c4 = classify_announcement("Announcement under Regulation 30 (LODR)-Newspaper Publication")
    assert c4["event_category"] == "routine_admin"
    assert c4["priority"] == "ROUTINE"
    assert c4["is_routine"] == 1

    c5 = classify_announcement("Disclosure Under Regulation 30 Of SEBI (LODR)", "Rs 1.40 crore GST penalty order imposed.")
    assert c5["event_category"] == "litigation_regulatory"
    assert c5["deal_value_inr_cr"] == 1.4


def test_idempotent_dedup_fingerprint():
    fp1 = make_dedup_fingerprint("HDFCBANK", "2026-12-15", "https://www.bseindia.com/stockinfo/AnnPdfOpen.aspx?Pname=abc.pdf#page=2")
    fp2 = make_dedup_fingerprint("hdfcbank", "2026-12-15", "https://www.bseindia.com/stockinfo/AnnPdfOpen.aspx?Pname=abc.pdf")
    assert fp1 == fp2
