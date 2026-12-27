"""Unit tests for the user-preferences report generator."""

from __future__ import annotations

import csv
import io
import json
import sqlite3
from pathlib import Path

import pytest
import yaml

from src.cli.generate_preference_report import generate_preference_report
from src.storage.schema import initialize_schema

_MARKER_START = "<!-- USER_PREFERENCES_STATS_START -->"
_MARKER_END = "<!-- USER_PREFERENCES_STATS_END -->"

_PAGE_TEMPLATE = f"""---
title: Browser User Preferences
layout: page
---

Intro text before the block.

{_MARKER_START}

stale content that must be replaced

{_MARKER_END}

Footer text after the block.
"""


def _insert(
    conn: sqlite3.Connection,
    *,
    url: str,
    country: str = "ESTONIA",
    scan_id: str,
    reachable: int = 1,
    features: list[str] | None = None,
    feature_sources: dict | None = None,
    override_signals: list[str] | None = None,
    design_systems: list[str] | None = None,
    checked: int = 0,
    total: int = 0,
    error: str | None = None,
    scanned_at: str = "2026-10-01T00:00:00+00:00",
) -> None:
    """Insert one scan result row."""
    conn.execute(
        """
        INSERT INTO url_preference_results
        (url, country_code, scan_id, is_reachable, meta_color_scheme,
         features, feature_sources, theme_toggle_hints, override_signals,
         design_systems, stylesheets_checked, stylesheets_total,
         error_message, scanned_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, '[]', ?, ?, ?, ?, ?, ?)
        """,
        (
            url,
            country,
            scan_id,
            reachable,
            None,
            json.dumps(features or []),
            json.dumps(feature_sources or {}),
            json.dumps(override_signals or []),
            json.dumps(design_systems or []),
            checked,
            total,
            error,
            scanned_at,
        ),
    )


def _make_db(tmp_path: Path) -> Path:
    """Create a database exercising current, stale, override-only, and dead URLs."""
    db_path = initialize_schema(f"sqlite:///{tmp_path / 'metadata.db'}")
    conn = sqlite3.connect(db_path)
    try:
        # URL A: prefers-color-scheme on day 1, replaced by forced-colors on day 2.
        _insert(
            conn,
            url="https://a.example.gov/",
            scan_id="preference-1",
            features=["prefers-color-scheme"],
            feature_sources={"prefers-color-scheme": {"html": 1}},
            checked=1,
            total=2,
            scanned_at="2026-10-01T00:00:00+00:00",
        )
        _insert(
            conn,
            url="https://a.example.gov/",
            scan_id="preference-2",
            features=["forced-colors"],
            feature_sources={"forced-colors": {"first_party_css": 3}},
            checked=2,
            total=2,
            scanned_at="2026-10-08T00:00:00+00:00",
        )
        # URL B: legacy override-only row on day 1 (includes raw forced-color-adjust),
        # clean day 2 scan without override.
        _insert(
            conn,
            url="https://b.example.gov/",
            scan_id="preference-1",
            features=["forced-color-adjust"],
            feature_sources={"forced-color-adjust": {"first_party_css": 1}},
            override_signals=["forced-color-adjust: none"],
            design_systems=["Example Design System"],
            checked=1,
            total=1,
            scanned_at="2026-10-01T00:00:00+00:00",
        )
        _insert(
            conn,
            url="https://b.example.gov/",
            scan_id="preference-2",
            features=[],
            override_signals=[],
            design_systems=["Example Design System"],
            checked=1,
            total=1,
            scanned_at="2026-10-08T00:00:00+00:00",
        )
        # URL C: stale/unconfirmed (usable on day 1, timeout on day 2).
        _insert(
            conn,
            url="https://c.example.gov/",
            scan_id="preference-1",
            features=["prefers-reduced-motion"],
            feature_sources={"prefers-reduced-motion": {"first_party_css": 2}},
            override_signals=["forced-color-adjust: none"],
            checked=1,
            total=1,
            scanned_at="2026-10-01T00:00:00+00:00",
        )
        _insert(
            conn,
            url="https://c.example.gov/",
            scan_id="preference-2",
            reachable=0,
            error="Timeout: timed out",
            scanned_at="2026-10-08T00:00:00+00:00",
        )
        # URL D: unreachable with no prior usable observation.
        _insert(
            conn,
            url="https://dead.example.gov/",
            scan_id="preference-1",
            reachable=0,
            error="Connection error: refused",
            scanned_at="2026-10-01T00:00:00+00:00",
        )
        conn.commit()
    finally:
        conn.close()
    return db_path


def _make_registry(tmp_path: Path) -> Path:
    """Write a two-entry design-system registry for adoption matching."""
    path = tmp_path / "design-systems.yaml"
    path.write_text(
        yaml.safe_dump({
            "design_systems": [{
                "name": "Example Design System",
                "country_code": "ESTONIA",
                "type": "design_system",
                "scope": "national",
                "url": "https://example.gov/design",
                "adoption_signatures": ["example-ds"],
                "confidence": "high",
                "needs_review": False,
            }, {
                "name": "Uncurated System",
                "country_code": "LATVIA",
                "type": "design_system",
                "scope": "national",
                "url": "https://lv.example/",
                "adoption_signatures": [],
                "confidence": "medium",
                "needs_review": True,
            }]
        }),
        encoding="utf-8",
    )
    return path


def _generate(tmp_path: Path, with_markers: bool = True, db_exists: bool = True):
    """Run the generator against temp inputs; return (ok, page, data, csv)."""
    db_path = _make_db(tmp_path) if db_exists else tmp_path / "missing.db"
    page_path = tmp_path / "user-preferences.md"
    page_path.write_text(_PAGE_TEMPLATE if with_markers else "no markers here", "utf-8")
    data_path = tmp_path / "user-preferences-data.json"
    csv_path = tmp_path / "user-preferences-data.csv"

    ok = generate_preference_report(
        db_path, page_path, data_path, csv_path,
        toon_seeds_dir=None, registry_path=_make_registry(tmp_path),
    )
    return ok, page_path, data_path, csv_path


class TestPageUpdate:
    """Marker injection into the Markdown page."""

    def test_success_replaces_stale_block(self, tmp_path: Path) -> None:
        ok, page_path, _, _ = _generate(tmp_path)
        content = page_path.read_text(encoding="utf-8")

        assert ok is True
        assert "stale content that must be replaced" not in content
        assert content.startswith("---")
        assert "Footer text after the block." in content
        assert content.count(_MARKER_START) == 1
        assert content.count(_MARKER_END) == 1

    def test_stats_block_reports_latest_and_stale_counts(self, tmp_path: Path) -> None:
        _, page_path, _, _ = _generate(tmp_path)
        content = page_path.read_text(encoding="utf-8")

        assert "**4** distinct pages attempted" in content
        assert "**2** of **4** attempted pages were reachable on their latest attempt" in content
        assert "**2** of **4** attempted pages have a usable latest observation" in content
        assert "**1** are stale/unconfirmed" in content
        assert "**1** are unreachable with no prior usable evidence" in content
        assert "**1** of **2** usable latest observations show at least one positive user-preference signal" in content
        assert "**2** ever seen across all scans" in content
        assert "Series break: latest attempt vs legacy historical union" in content

    def test_feature_table_separates_latest_and_ever_seen(self, tmp_path: Path) -> None:
        _, page_path, _, _ = _generate(tmp_path)
        content = page_path.read_text(encoding="utf-8")

        assert "| Dark/light colour scheme (`prefers-color-scheme`) | 0 | 0.0% | 1 |" in content
        assert "| Forced colours / high contrast (`forced-colors`) | 1 | 50.0% | 1 |" in content
        assert "| Reduced motion (`prefers-reduced-motion`) | 0 | 0.0% | 1 |" in content

    def test_design_system_table_includes_adoption_and_gaps(self, tmp_path: Path) -> None:
        _, page_path, _, _ = _generate(tmp_path)
        content = page_path.read_text(encoding="utf-8")

        assert "Example Design System" in content
        assert "Uncurated System" in content
        assert "not curated" in content
        assert "| 1 | 1 |" in content

    def test_missing_markers_returns_false(self, tmp_path: Path) -> None:
        ok, page_path, data_path, _ = _generate(tmp_path, with_markers=False)

        assert ok is False
        assert page_path.read_text(encoding="utf-8") == "no markers here"
        assert data_path.exists()

    def test_missing_database_yields_empty_state(self, tmp_path: Path) -> None:
        ok, page_path, data_path, _ = _generate(tmp_path, db_exists=False)
        content = page_path.read_text(encoding="utf-8")

        assert ok is True
        assert "_No scan data yet" in content
        payload = json.loads(data_path.read_text(encoding="utf-8"))
        assert payload["summary"]["total_scanned"] == 0
        assert payload["by_url"] == []


class TestDataAggregates:
    """JSON aggregates must be recomputable from the by_url array."""

    @pytest.fixture()
    def payload(self, tmp_path: Path) -> dict:
        _, _, data_path, _ = _generate(tmp_path)
        return json.loads(data_path.read_text(encoding="utf-8"))

    def test_summary_matches_by_url_recomputation(self, payload: dict) -> None:
        rows = payload["by_url"]
        summary = payload["summary"]
        usable = [r for r in rows if r["latest_attempt_usable"]]

        assert summary["total_scanned"] == len(rows)
        assert summary["total_reachable"] == sum(1 for r in rows if r["is_reachable"])
        assert summary["total_ever_reachable"] == sum(
            1 for r in rows if r["ever_seen"]["is_reachable"]
        )
        assert summary["total_latest_attempt_usable"] == len(usable)
        assert summary["total_stale_unconfirmed"] == sum(
            1 for r in rows if r["evidence_status"] == "stale_unconfirmed"
        )
        assert summary["total_unreachable_no_prior"] == sum(
            1 for r in rows if r["evidence_status"] == "unreachable_no_prior_evidence"
        )
        assert summary["total_with_signals"] == sum(1 for r in usable if r["features"])
        assert summary["total_ever_with_signals"] == sum(
            1 for r in rows if r["ever_seen"]["features"]
        )
        assert summary["total_css_checked"] == sum(
            1 for r in usable if r["stylesheets_checked"] > 0
        )
        assert summary["total_with_override_risk"] == sum(
            1 for r in usable if r["override_signals"]
        )
        assert summary["total_ever_with_override_risk"] == sum(
            1 for r in rows if r["ever_seen"]["override_signals"]
        )
        assert summary["total_with_design_system"] == sum(
            1 for r in usable if r["design_systems"]
        )

    def test_feature_counts_recompute_from_by_url(self, payload: dict) -> None:
        recomputed: dict[str, int] = {}
        recomputed_ever: dict[str, int] = {}
        for row in payload["by_url"]:
            if row["latest_attempt_usable"]:
                for feature in row["features"]:
                    recomputed[feature] = recomputed.get(feature, 0) + 1
            for feature in row["ever_seen"]["features"]:
                recomputed_ever[feature] = recomputed_ever.get(feature, 0) + 1

        assert payload["summary"]["feature_counts"] == recomputed
        assert payload["summary"]["ever_seen_feature_counts"] == recomputed_ever
        assert recomputed == {"forced-colors": 1}
        assert recomputed_ever == {
            "forced-colors": 1,
            "prefers-color-scheme": 1,
            "prefers-reduced-motion": 1,
        }

    def test_removed_signal_moves_to_ever_seen_only(self, payload: dict) -> None:
        """Day 1 signal absent on day 2 stays in ever_seen, not latest_attempt."""
        url_a = next(
            r for r in payload["by_url"] if r["url"] == "https://a.example.gov/"
        )
        assert url_a["evidence_status"] == "current"
        assert url_a["features"] == ["forced-colors"]
        assert url_a["feature_sources"] == {"forced-colors": {"first_party_css": 3}}
        assert url_a["ever_seen"]["features"] == [
            "forced-colors",
            "prefers-color-scheme",
        ]
        assert url_a["stylesheets_checked"] == 2
        assert url_a["completeness"] == "unknown_legacy"
        assert url_a["last_scanned"] == "2026-10-08T00:00:00+00:00"
        assert url_a["legacy_union"]["features"] == [
            "forced-colors",
            "prefers-color-scheme",
        ]

    def test_override_removal_and_exclusion_from_positive_signals(
        self, payload: dict
    ) -> None:
        """Later clean scan drops override risk; legacy raw override is not positive."""
        url_b = next(
            r for r in payload["by_url"] if r["url"] == "https://b.example.gov/"
        )
        assert url_b["evidence_status"] == "current"
        assert url_b["override_signals"] == []
        assert url_b["features"] == []
        assert url_b["ever_seen"]["override_signals"] == ["forced-color-adjust: none"]
        assert url_b["ever_seen"]["override_properties"] == ["forced-color-adjust"]
        assert url_b["ever_seen"]["features"] == []
        # Legacy union preserves the pre-P0 raw feature count for series-break auditing.
        assert url_b["legacy_union"]["features"] == ["forced-color-adjust"]
        assert url_b["legacy_union"]["override_signals"] == ["forced-color-adjust: none"]

    def test_failed_rescan_retains_dated_prior_evidence_as_stale(
        self, payload: dict
    ) -> None:
        """Timeout after usable scan exposes failure and flags prior evidence stale."""
        url_c = next(
            r for r in payload["by_url"] if r["url"] == "https://c.example.gov/"
        )
        assert url_c["evidence_status"] == "stale_unconfirmed"
        assert url_c["latest_attempt_usable"] is False
        assert url_c["is_reachable"] is False
        assert "Timeout" in url_c["error_message"]
        assert url_c["html_tier_status"] == "unreachable"
        assert url_c["css_tier_status"] == "not_run"
        assert url_c["features"] == []
        assert url_c["latest_usable"]["scanned_at"] == "2026-10-01T00:00:00+00:00"
        assert url_c["latest_usable"]["features"] == ["prefers-reduced-motion"]
        assert url_c["last_usable_scanned"] == "2026-10-01T00:00:00+00:00"
        assert url_c["last_scanned"] == "2026-10-08T00:00:00+00:00"

    def test_legacy_union_summary_matches_old_semantics(self, payload: dict) -> None:
        legacy = payload["legacy_union_summary"]
        assert legacy["total_reachable"] == 3
        assert legacy["total_with_signals"] == 3  # includes URL B raw forced-color-adjust
        assert legacy["total_with_override_risk"] == 2  # URL B and URL C

    def test_by_country_aggregates(self, payload: dict) -> None:
        estonia = next(
            r for r in payload["by_country"] if r["country_code"] == "ESTONIA"
        )
        assert estonia["total_scanned"] == 4
        assert estonia["total_reachable"] == 2
        assert estonia["total_latest_attempt_usable"] == 2
        assert estonia["total_stale_unconfirmed"] == 1
        assert estonia["total_with_signals"] == 1
        assert estonia["total_with_override_risk"] == 0
        assert estonia["total_ever_with_override_risk"] == 2

    def test_tied_timestamps_resolve_deterministically_by_scan_id(
        self, tmp_path: Path
    ) -> None:
        db_path = initialize_schema(f"sqlite:///{tmp_path / 'tie.db'}")
        conn = sqlite3.connect(db_path)
        try:
            _insert(
                conn,
                url="https://tie.example.gov/",
                scan_id="scan-b",
                features=["prefers-color-scheme"],
                scanned_at="2026-10-01T00:00:00+00:00",
            )
            _insert(
                conn,
                url="https://tie.example.gov/",
                scan_id="scan-a",
                features=["forced-colors"],
                scanned_at="2026-10-01T00:00:00+00:00",
            )
            conn.commit()
        finally:
            conn.close()

        page_path = tmp_path / "page.md"
        page_path.write_text(_PAGE_TEMPLATE, encoding="utf-8")
        data_path = tmp_path / "data.json"
        csv_path = tmp_path / "data.csv"
        generate_preference_report(
            db_path, page_path, data_path, csv_path,
            toon_seeds_dir=None, registry_path=_make_registry(tmp_path),
        )
        payload = json.loads(data_path.read_text(encoding="utf-8"))
        row = payload["by_url"][0]
        assert row["latest_attempt"]["scan_id"] == "scan-b"
        assert row["features"] == ["prefers-color-scheme"]

    def test_registry_coverage_is_published(self, payload: dict) -> None:
        coverage = payload["design_system_registry"]["coverage"]
        assert coverage["total"] == 2
        assert coverage["with_adoption_signatures"] == 1
        assert coverage["needs_review"] == 1

        entries = {e["name"]: e for e in payload["design_system_registry"]["entries"]}
        assert entries["Example Design System"]["pages_matched"] == 1
        assert entries["Example Design System"]["ever_seen_pages_matched"] == 1
        assert entries["Uncurated System"]["pages_matched"] == 0


class TestCsvOutput:
    """The CSV mirrors by_url with latest-attempt and ever-seen columns."""

    @pytest.fixture()
    def rows(self, tmp_path: Path) -> list[dict[str, str]]:
        _, _, _, csv_path = _generate(tmp_path)
        raw = csv_path.read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf"), "CSV must carry a UTF-8 BOM"
        text = raw.decode("utf-8-sig")
        return list(csv.DictReader(io.StringIO(text)))

    def test_one_row_per_url(self, rows: list[dict[str, str]]) -> None:
        assert len(rows) == 4

    def test_boolean_columns_support_recomputation(self, rows: list[dict[str, str]]) -> None:
        row_a = next(r for r in rows if r["url"] == "https://a.example.gov/")
        assert row_a["evidence_status"] == "current"
        assert row_a["prefers-color-scheme"] == "0"
        assert row_a["forced-colors"] == "1"
        assert row_a["ever_seen_features"] == "forced-colors|prefers-color-scheme"
        assert row_a["attempt_count"] == "2"

        row_b = next(r for r in rows if r["url"] == "https://b.example.gov/")
        assert row_b["forced-color-adjust-none"] == "0"
        assert row_b["ever_seen_override_signals"] == "forced-color-adjust: none"
        assert row_b["design_systems"] == "Example Design System"

        row_c = next(r for r in rows if r["url"] == "https://c.example.gov/")
        assert row_c["evidence_status"] == "stale_unconfirmed"
        assert row_c["latest_attempt_usable"] == "0"
        assert row_c["prefers-reduced-motion"] == "0"
        assert row_c["ever_seen_features"] == "prefers-reduced-motion"

    def test_signal_total_matches_json_summary(self, rows: list[dict[str, str]]) -> None:
        assert sum(int(r["forced-colors"]) for r in rows) == 1
        assert sum(int(r["prefers-color-scheme"]) for r in rows) == 0
        assert sum(int(r["prefers-reduced-motion"]) for r in rows) == 0
