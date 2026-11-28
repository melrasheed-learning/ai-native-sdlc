from monitor import rollback_decision

CURRENT = "ca-claims--rel-2-1-bbbbbbb"
PREVIOUS = "ca-claims--rel-1-1-aaaaaaa"
OPERATION = "GET /api/claims/{claimId}/status"


def row(version: str, requests: int, failed: int) -> dict:
    return {"AppVersion": version, "requests": requests, "failed": failed}


def test_release_that_broke_requests_served_cleanly_before_is_rolled_back():
    eligible, reason = rollback_decision([row(CURRENT, 40, 40), row(PREVIOUS, 30, 0)], CURRENT, OPERATION, 0.03)
    assert eligible
    assert "rel-1-1-aaaaaaa" in reason


def test_defect_that_predates_the_release_is_fixed_forward():
    eligible, reason = rollback_decision([row(CURRENT, 40, 40), row(PREVIOUS, 25, 25)], CURRENT, OPERATION, 0.03)
    assert not eligible
    assert "predates" in reason


def test_requests_no_earlier_release_has_seen_are_fixed_forward():
    # A partner sends inputs nobody sent before: the earlier release served the route cleanly, but not these
    # requests, so the query returns only the current release.
    eligible, reason = rollback_decision([row(CURRENT, 40, 40)], CURRENT, OPERATION, 0.03)
    assert not eligible
    assert "no earlier release served" in reason


def test_too_few_earlier_requests_are_not_evidence_for_a_rollback():
    eligible, _ = rollback_decision([row(CURRENT, 40, 40), row(PREVIOUS, 2, 0)], CURRENT, OPERATION, 0.03)
    assert not eligible
