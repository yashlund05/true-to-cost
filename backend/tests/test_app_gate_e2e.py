"""End-to-end approval-gate and audit tests against the SERVED app (``app.main``).

Uses ``create_app()`` + ``TestClient`` with Sample Case A (no network, no Gemini key):
- sample -> extract (force_reextract) -> analyze
- zero approvals -> HTTP 403 APPROVAL_REQUIRED
- approve 2 of 5 R1 findings -> both bank_grievance and rbi_ombudsman drafts (201)
  contain ONLY those 2 charges and their exact sum; unapproved finding -> 403
- approve all 5 R1 findings -> draft contains Rs. 26,720.00 and nominal APR 18.82%
- GET /api/cases/{case_id}/audit -> 200, chain_valid True, error None, monotonic
  sequence_no, covering sample/extract/analyze/blocked-403/approval/draft events
- auth/isolation on /audit: no token -> 401, second session -> 403 FORBIDDEN
  (404 valid-session-with-missing-case is intentionally skipped because the public
  store interface does not expose a way to keep a valid session without its case)
- strict xfail documenting that served ``generate_draft`` headlines effective APR
  (15.89% / 20.53%) instead of the product nominal headline (14.84% -> 18.82%)
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import clear_config_cache
from app.dependencies import reset_rate_limiter, set_store_for_tests
from app.main import create_app
from app.store import InMemoryCaseStore


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("STORAGE_MODE", "memory")
    monkeypatch.setenv("DEMO_FALLBACK_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    clear_config_cache()
    set_store_for_tests(InMemoryCaseStore())
    reset_rate_limiter()
    app = create_app()
    with TestClient(app) as tc:
        yield tc
    clear_config_cache()
    set_store_for_tests(None)


def _auth_header(token: str) -> dict[str, str]:
    return {"X-Case-Session": token}


def _setup_sample_case(client: TestClient) -> tuple[str, str, list[dict]]:
    sample_res = client.post("/api/sample", json={"case_key": "case_a"})
    assert sample_res.status_code == 201, sample_res.text
    sample = sample_res.json()
    case_id = sample["case_id"]
    token = sample["session_token"]
    client.cookies.clear()

    ext_res = client.post(
        f"/api/cases/{case_id}/extract",
        headers=_auth_header(token),
        json={"force_reextract": True},
    )
    assert ext_res.status_code == 200, ext_res.text

    an_res = client.post(
        f"/api/cases/{case_id}/analyze",
        headers=_auth_header(token),
        json={"include_ai_summary": False},
    )
    assert an_res.status_code == 200, an_res.text
    r1_findings = [f for f in an_res.json()["findings"] if f["rule_id"] == "R1"]
    assert len(r1_findings) == 5
    return case_id, token, r1_findings


def test_served_app_approval_gate_and_audit_e2e(client: TestClient) -> None:
    case_id, token, r1_findings = _setup_sample_case(client)
    headers = _auth_header(token)

    r1_ids = [f["finding_id"] for f in r1_findings]
    chosen = r1_findings[:2]
    excluded = r1_findings[2:]
    chosen_ids = [f["finding_id"] for f in chosen]
    excluded_ids = [f["finding_id"] for f in excluded]
    chosen_sum = sum(float(f["amount_impact_inr"]) for f in chosen)
    chosen_sum_str = f"Rs. {chosen_sum:,.2f}"

    # 1. Draft with ZERO approvals -> 403 APPROVAL_REQUIRED
    blocked = client.post(
        f"/api/cases/{case_id}/draft",
        headers=headers,
        json={"draft_type": "bank_grievance", "finding_ids": [r1_ids[0]]},
    )
    assert blocked.status_code == 403, blocked.text
    assert blocked.json()["error"]["code"] == "APPROVAL_REQUIRED"

    # 2. Approve exactly 2 of the 5 R1 findings
    appr_2 = client.post(
        f"/api/cases/{case_id}/approvals",
        headers=headers,
        json={
            "approved_finding_ids": chosen_ids,
            "rejected_finding_ids": [],
            "confirmed_accuracy": True,
            "borrower_name": "Aarav Mehta",
        },
    )
    assert appr_2.status_code == 200, appr_2.text

    # 3. Requesting an unapproved finding -> 403 APPROVAL_REQUIRED
    blocked_unappr = client.post(
        f"/api/cases/{case_id}/draft",
        headers=headers,
        json={"draft_type": "bank_grievance", "finding_ids": [excluded_ids[0]]},
    )
    assert blocked_unappr.status_code == 403, blocked_unappr.text
    assert blocked_unappr.json()["error"]["code"] == "APPROVAL_REQUIRED"

    # Reset AI rate-limit bucket (5 req/min tier) before generating remaining drafts
    reset_rate_limiter()

    # 4. Draft succeeds (201) for BOTH bank_grievance and rbi_ombudsman
    for draft_type in ("bank_grievance", "rbi_ombudsman"):
        dr = client.post(
            f"/api/cases/{case_id}/draft",
            headers=headers,
            json={"draft_type": draft_type, "finding_ids": chosen_ids},
        )
        assert dr.status_code == 201, dr.text
        draft = dr.json()["draft"]
        body = draft["body_markdown"]
        assert draft["approved_finding_ids"] == chosen_ids
        assert chosen_sum_str in body
        for f in chosen:
            assert f["finding_id"] in body
            assert f"Rs. {float(f['amount_impact_inr']):,.2f}" in body
        for f in excluded:
            assert f["finding_id"] not in body
            # Extract unique charge label inside parentheses of title
            label = f["title"].split("(", 1)[-1].rstrip(")")
            assert label not in body
            assert f"Rs. {float(f['amount_impact_inr']):,.2f}" not in body

    # 5. Approve all 5 R1 findings -> draft contains Rs. 26,720.00 and nominal APR 18.82%
    appr_5 = client.post(
        f"/api/cases/{case_id}/approvals",
        headers=headers,
        json={
            "approved_finding_ids": r1_ids,
            "rejected_finding_ids": [],
            "confirmed_accuracy": True,
            "borrower_name": "Aarav Mehta",
        },
    )
    assert appr_5.status_code == 200, appr_5.text

    dr_all = client.post(
        f"/api/cases/{case_id}/draft",
        headers=headers,
        json={"draft_type": "bank_grievance", "finding_ids": r1_ids},
    )
    assert dr_all.status_code == 201, dr_all.text
    body_all = dr_all.json()["draft"]["body_markdown"]
    assert "Rs. 26,720.00" in body_all
    assert "18.82%" in body_all

    # 6. GET /api/cases/{case_id}/audit -> 200, chain_valid True, error None, monotonic events
    audit_res = client.get(f"/api/cases/{case_id}/audit", headers=headers)
    assert audit_res.status_code == 200, audit_res.text
    audit_body = audit_res.json()
    assert audit_body["case_id"] == case_id
    assert audit_body["chain_valid"] is True
    assert audit_body["error"] is None

    events = audit_body["events"]
    seq_nos = [e["sequence_no"] for e in events]
    assert seq_nos == list(range(1, len(events) + 1))

    event_types = [e["event_type"] for e in events]
    expected_subseq = [
        "SAMPLE_CASE_LOADED",
        "EXTRACTION_COMPLETED",
        "ANALYSIS_COMPLETED",
        "DRAFT_BLOCKED_403",
        "APPROVAL_RECORDED",
        "DRAFT_CREATED",
    ]
    pos = 0
    for ev_type in event_types:
        if pos < len(expected_subseq) and ev_type == expected_subseq[pos]:
            pos += 1
    assert pos == len(expected_subseq), f"Expected subsequence {expected_subseq} not in order in {event_types}"

    # 7. Audit auth & isolation: no token -> 401; second session -> 403 FORBIDDEN
    unauth = client.get(f"/api/cases/{case_id}/audit")
    assert unauth.status_code == 401, unauth.text
    assert unauth.json()["error"]["code"] == "UNAUTHORIZED"

    other_case = client.post("/api/cases", json={"title": "Other Session Case"})
    assert other_case.status_code == 201, other_case.text
    other_token = other_case.json()["session_token"]
    client.cookies.clear()

    forbidden = client.get(f"/api/cases/{case_id}/audit", headers=_auth_header(other_token))
    assert forbidden.status_code == 403, forbidden.text
    assert forbidden.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.xfail(
    strict=True,
    reason="served generate_draft headlines effective APR; product headline is nominal 14.84% -> 18.82%",
)
def test_served_draft_apr_headline_is_nominal_not_effective(client: TestClient) -> None:
    case_id, token, r1_findings = _setup_sample_case(client)
    headers = _auth_header(token)
    r1_ids = [f["finding_id"] for f in r1_findings]

    appr = client.post(
        f"/api/cases/{case_id}/approvals",
        headers=headers,
        json={
            "approved_finding_ids": r1_ids,
            "rejected_finding_ids": [],
            "confirmed_accuracy": True,
            "borrower_name": "Aarav Mehta",
        },
    )
    assert appr.status_code == 200, appr.text

    dr = client.post(
        f"/api/cases/{case_id}/draft",
        headers=headers,
        json={"draft_type": "bank_grievance", "finding_ids": r1_ids},
    )
    assert dr.status_code == 201, dr.text
    body = dr.json()["draft"]["body_markdown"]
    apr_lines = [line for line in body.splitlines() if "APR" in line]
    headline = "\n".join(apr_lines)
    assert "14.84%" in headline
    assert "18.82%" in headline
    assert "primary" not in headline.lower() or "20.53%" not in headline
    assert "20.53%" not in headline
    assert "15.89%" not in headline
