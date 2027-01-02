"""Offline checks for explicit inference outcomes, old data and local exports."""
from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path
from typing import Any
from unittest.mock import patch

import httpx
import pytest

from src.cli.discover_services import classify_candidates
from src.services.inventory_sweep import Reviewed, Seed, process_seed
from src.services.service_discovery import (
    LinkParser, PublicFetcher, classification_outcome, classify, pending_export,
    review_suggestion, review_summary,
)

COUNTRY = "DENMARK"
ROOT = "https://public.example.gov/"
ENDPOINT = "http://127.0.0.1:8080/v1"


def row() -> dict[str, Any]:
    """Synthetic public-service link evidence."""
    return {
        "country": COUNTRY, "url": ROOT + "birth", "source_url": ROOT,
        "linked_url": ROOT + "birth", "domain": "public.example.gov",
        "anchor_text": "Register a birth", "target": {"status": "not_allowlisted"},
    }


def model_json(**changes: Any) -> str:
    """Return a minimal model output with optional invalid or uncertain fields."""
    return json.dumps({
        "site_type": "public_transaction", "life_events": ["birth_parenthood"],
        "evidence": "Register a birth", **changes,
    })


@pytest.mark.parametrize(("raw", "outcome"), [
    ("", "empty_response"),
    ("   ", "empty_response"),
    ("not JSON", "invalid_json"),
    ("[]", "invalid_schema"),
    ('{"site_type":"bad","life_events":[]}', "invalid_schema"),
    (model_json(life_events=["invalid"]), "invalid_schema"),
    (model_json(evidence="not in supplied text"), "evidence_mismatch"),
    (model_json(evidence=""), "invalid_schema"),
    (model_json(site_type="unknown", life_events=[], evidence=""),
     "insufficient_evidence"),
    (model_json(site_type="unknown"), "insufficient_evidence"),
    (model_json(), "classified"),
    (model_json(operator="unknown", public_access="unknown"), "classified"),
    (model_json(service_kind="invalid"), "classified"),
])
def test_model_diagnostics(raw: str, outcome: str) -> None:
    """Only actual validation failures receive failure outcomes."""
    result = review_suggestion(raw, row())
    assert result["classification_outcome"] == outcome
    if outcome not in ("classified", "insufficient_evidence"):
        assert result["site_type"] == "unknown"
        assert result["life_events"] == []
        assert result["evidence"] == ""


@pytest.mark.parametrize(("case", "outcome"), [
    ("timeout", "timeout"),
    ("connection", "request_error"),
    ("status", "request_error"),
    ("bad_envelope", "invalid_json"),
    ("missing_choice", "invalid_schema"),
    ("null_content", "empty_response"),
    ("wrong_content_type", "invalid_schema"),
    ("empty_content", "empty_response"),
    ("invalid_model_json", "invalid_json"),
    ("model_abstains", "insufficient_evidence"),
    ("valid", "classified"),
])
def test_transport_outcomes_are_safe_and_measured(case: str, outcome: str) -> None:
    """Use an offline transport; diagnostics never contain raw error text."""
    def respond(request: httpx.Request) -> httpx.Response:
        if case == "timeout":
            raise httpx.ReadTimeout("private error text", request=request)
        if case == "connection":
            raise httpx.ConnectError("private error text", request=request)
        if case == "status":
            return httpx.Response(503, text="private error text")
        if case == "bad_envelope":
            return httpx.Response(200, text="private error text")
        if case == "missing_choice":
            return httpx.Response(200, json={"choices": []})
        raw = {
            "null_content": None,
            "wrong_content_type": {"private": "error text"},
            "empty_content": "",
            "invalid_model_json": "private error text",
            "model_abstains": model_json(site_type="unknown", life_events=[], evidence=""),
            "valid": model_json(),
        }[case]
        return httpx.Response(200, json={"choices": [{"message": {"content": raw}}]})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = classify(client, ENDPOINT, "small", row())
    assert result["classification_outcome"] == outcome
    assert type(result["classification_elapsed_ms"]) is int
    assert result["classification_elapsed_ms"] >= 0
    assert "private error text" not in json.dumps(result)


def test_deadline_preserves_candidate_without_model_call() -> None:
    """The session deadline is not an inference failure or model abstention."""
    page = LinkParser()
    page.feed('<a href="/birth">Register a birth</a>')
    with httpx.Client() as client:
        fetcher = PublicFetcher(client, set())
        with patch.object(fetcher, "observe_once", return_value=({"status": "fetched"}, page)):
            with patch(__name__ + ".classify", side_effect=AssertionError("unexpected model call")) as model:
                _, results, _ = process_seed(
                    COUNTRY, Seed(ROOT), {}, {ROOT}, set(),
                    Reviewed(set(), set(), set()), fetcher, model,
                    2, 0, lambda _: None,
                )
    assert results[0]["classification_outcome"] == "deadline_not_attempted"
    assert "classification_elapsed_ms" not in results[0]


def test_legacy_and_sanitized_diagnostics() -> None:
    """Old data cannot reveal past causes; raw strings cannot pass the allowlist."""
    old = dict(row(), site_type="unknown")
    legacy = dict(row(), site_type="public_information", url=ROOT + "old",
                  linked_url=ROOT + "old")
    current = dict(row(), url=ROOT + "new", linked_url=ROOT + "new",
                   classification_outcome="timeout", classification_elapsed_ms=2000)
    bad = dict(row(), url=ROOT + "bad", linked_url=ROOT + "bad",
               classification_outcome="private error", classification_elapsed_ms=-1)
    reviewed = dict(old, review_status="approved")
    assert classification_outcome(reviewed) == "legacy_untracked"
    rows = [old, legacy, current, bad]
    report = review_summary(rows)
    assert report["classification_outcomes"] == {
        "legacy_unknown": 2, "legacy_untracked": 1, "timeout": 1,
    }
    clean = pending_export({"country": COUNTRY, "candidates": rows})
    assert [item["classification_outcome"] for item in clean["candidates"]] == [
        "legacy_unknown", "legacy_untracked", "timeout", "legacy_unknown",
    ]
    assert clean["candidates"][2]["classification_elapsed_ms"] == 2000
    assert "classification_elapsed_ms" not in clean["candidates"][3]
    assert "private error" not in json.dumps(clean)
    audit = pending_export({"country": COUNTRY, "kind": "inventory_audit",
                            "candidates": [old]})
    assert "classification_outcome" not in audit["candidates"][0]


def test_stage_cache_hit_is_not_a_new_inference_measurement(tmp_path: Path) -> None:
    """Validated results cache; failed or abstained suggestions do not."""
    cache = tmp_path / "cache.json"
    args = Namespace(model="small", model_revision="test")
    first, second, third = row(), row(), row()
    result = dict(review_suggestion(model_json(), first), classification_elapsed_ms=17)
    with httpx.Client() as client, patch(
        "src.cli.discover_services.classify", return_value=result,
    ) as infer:
        classify_candidates([first], args, client, cache)
        classify_candidates([second], args, client, cache)
        assert infer.call_count == 1
    assert first["classification_elapsed_ms"] == 17
    assert second["classification_outcome"] == "classified"
    assert second["classification_cache_hit"] is True
    assert "classification_elapsed_ms" not in second
    with httpx.Client() as client, patch(
        "src.cli.discover_services.classify",
        return_value=review_suggestion("", third),
    ) as infer:
        classify_candidates([third], args, client, tmp_path / "empty-cache.json")
        assert infer.call_count == 1
    assert not (tmp_path / "empty-cache.json").exists()
