"""CLI tool to generate the user-preferences + design-systems stats page.

Queries the metadata database for user-preference scan signals (EN 301 549
clause 9.7 evidence: ``prefers-color-scheme``, ``prefers-reduced-motion``,
``prefers-contrast``, ``prefers-reduced-transparency``, ``forced-colors``,
the ``color-scheme`` property, ``forced-color-adjust: none`` override risk)
and design-system adoption, then:

- updates ``docs/user-preferences.md`` between
  ``<!-- USER_PREFERENCES_STATS_START -->`` and
  ``<!-- USER_PREFERENCES_STATS_END -->`` markers,
- writes ``docs/user-preferences-data.json`` with a ``by_url`` array,
- writes ``docs/user-preferences-data.csv`` (UTF-8 BOM, one row per URL).

Per-URL history semantics (P0, issue #168):

- Each ``(country_code, url)`` group keeps three distinct views rather than
  merging all historical rows together:
  1. ``latest_attempt``: the newest row ordered by ``(scanned_at, scan_id)``.
  2. ``latest_usable``: the newest reachable row with no page-level error.
     When a failed or errored scan follows a usable scan, the URL is labelled
     ``stale_unconfirmed`` so the failed attempt is never hidden and prior
     evidence is never presented as current.
  3. ``ever_seen``: the cumulative historical union across all rows.
- A separate ``legacy_union_summary`` preserves the pre-P0 union calculation so
  the unavoidable series break remains auditable.
- Legacy rows carry ``completeness: "unknown_legacy"`` because the existing
  schema does not record byte truncation, per-stylesheet HTTP status codes, or
  detector version metadata.
- Override evidence (``forced-color-adjust`` / ``forced-color-adjust: none``)
  is separated from positive ``PREFERENCE_FEATURES``.

Every aggregate in the Markdown page and the JSON ``summary`` is computed
from the per-URL records that also populate ``by_url``, so a reader can
independently recompute the published counts by grouping the ``by_url`` rows
(AGENTS.md, "Independent Verification"). The JSON/CSV files are workflow
artifacts rather than committed files.

**Interpretation limit:** these are signals of effort, not conformance
verdicts. Clause 9.7 is a "do not block or override" rule; absence of a media
query is not a failure, and presence of one is not a pass.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from src.cli._report_common import count_toon_seed_urls
from src.lib.country_utils import country_code_to_display_name
from src.lib.design_system_registry import DesignSystemRegistry
from src.lib.settings import load_settings
from src.services.preference_scanner import PREFERENCE_FEATURES

# ---------------------------------------------------------------------------
# Constants and HTML comment markers
# ---------------------------------------------------------------------------

_STATS_MARKER_START = "<!-- USER_PREFERENCES_STATS_START -->"
_STATS_MARKER_END = "<!-- USER_PREFERENCES_STATS_END -->"

REPORT_SCHEMA_VERSION = "2.0-p0-history-semantics"
LEGACY_DETECTOR_VERSION = "legacy-regex-v1"
_POSITIVE_FEATURES = frozenset(PREFERENCE_FEATURES)

# Table label for each detected feature, in report order.
_FEATURE_LABELS: list[tuple[str, str]] = [
    ("prefers-color-scheme", "Dark/light colour scheme (`prefers-color-scheme`)"),
    ("color-scheme", "Declared colour scheme (`color-scheme`)"),
    ("prefers-reduced-motion", "Reduced motion (`prefers-reduced-motion`)"),
    ("prefers-contrast", "Increased contrast (`prefers-contrast`)"),
    ("prefers-reduced-transparency", "Reduced transparency (`prefers-reduced-transparency`)"),
    ("forced-colors", "Forced colours / high contrast (`forced-colors`)"),
]

_CSS_TIER_LABELS: list[tuple[str, str]] = [
    ("all_listed_checked", "All listed stylesheets checked (legacy completeness unknown)"),
    ("partial_or_capped", "Partial or capped stylesheets checked"),
    ("not_checked", "Stylesheets listed, none checked"),
    ("not_applicable_no_stylesheets", "No linked stylesheets listed"),
    ("not_run", "CSS tier not run (latest attempt unreachable or errored)"),
]

_METHOD_NOTE = (
    "Signals are collected from the page HTML (inline styles, "
    "`<meta name=\"color-scheme\">`, `matchMedia` scripts) and from fetched "
    "stylesheets (capped at 6 per page; shared CSS is cached). They are "
    "evidence of effort, **not** EN 301 549 v4.1.1 clause 9.7 conformance: "
    "a page with no media query can still comply, and a page with one can "
    "still break in forced-colours mode. Only manual testing can clear a site. "
    "Legacy rows carry unknown full-page completeness and use regex matching "
    "that can capture comments, code samples, or vendor rules."
)

_CSV_FIELDNAMES = [
    "country_code",
    "url",
    "domain",
    "evidence_status",
    "latest_attempt_usable",
    "is_reachable",
    "html_tier_status",
    "css_tier_status",
    "completeness",
    "detector_version",
    "meta_color_scheme",
    "features",
    "override_properties",
    "override_signals",
    "design_systems",
    "theme_toggle_hints",
    "stylesheets_checked",
    "stylesheets_total",
    "error_message",
    "prefers-color-scheme",
    "prefers-reduced-motion",
    "prefers-contrast",
    "prefers-reduced-transparency",
    "forced-colors",
    "color-scheme",
    "forced-color-adjust-none",
    "last_scanned",
    "last_usable_scanned",
    "ever_seen_features",
    "ever_seen_override_signals",
    "attempt_count",
]


# ---------------------------------------------------------------------------
# Parsing and observation helpers
# ---------------------------------------------------------------------------

def _parse_json_list(raw: str | None) -> list[str]:
    """Return a string list parsed from a JSON column value."""
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return [item for item in parsed if isinstance(item, str)] if isinstance(parsed, list) else []


def _parse_json_dict(raw: str | None) -> dict[str, Any]:
    """Return a dict parsed from a JSON column value (empty on failure)."""
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _hostname_from_url(url: str) -> str:
    """Return the hostname portion of a URL, or an empty string on failure."""
    try:
        return urlparse(url).hostname or ""
    except ValueError:
        return ""


def _copy_sources(raw_sources: dict[str, Any]) -> dict[str, dict[str, int]]:
    """Return a validated copy of a single scan row's ``feature_sources``."""
    copied: dict[str, dict[str, int]] = {}
    for feature, counts in raw_sources.items():
        if not isinstance(counts, dict):
            continue
        valid_counts = {
            str(origin): count
            for origin, count in counts.items()
            if isinstance(count, int)
        }
        if valid_counts:
            copied[str(feature)] = valid_counts
    return copied


def _merge_sources(
    existing: dict[str, dict[str, int]],
    incoming: dict[str, dict[str, int]],
) -> dict[str, dict[str, int]]:
    """Merge two feature_sources dicts for the legacy union comparison only."""
    merged: dict[str, dict[str, int]] = {
        feature: dict(counts) for feature, counts in existing.items()
    }
    for feature, counts in incoming.items():
        target = merged.setdefault(feature, {})
        for origin, count in counts.items():
            target[origin] = max(target.get(origin, 0), count)
    return merged


def _classify_tiers(
    is_reachable: bool,
    error_message: str,
    stylesheets_checked: int,
    stylesheets_total: int,
) -> tuple[str, str]:
    """Return ``(html_tier_status, css_tier_status)`` for a single scan row."""
    if not is_reachable:
        return "unreachable", "not_run"
    if error_message:
        return "error", "not_run"
    if stylesheets_total <= 0:
        return "observed", "not_applicable_no_stylesheets"
    if stylesheets_checked <= 0:
        return "observed", "not_checked"
    if stylesheets_checked < stylesheets_total:
        return "observed", "partial_or_capped"
    return "observed", "all_listed_checked"


def _normalize_row(row: sqlite3.Row) -> dict[str, Any]:
    """Convert one SQLite row into a self-contained observation dict."""
    raw_features = sorted(set(_parse_json_list(row["features"])))
    positive_features = [f for f in raw_features if f in _POSITIVE_FEATURES]
    override_properties = [f for f in raw_features if f not in _POSITIVE_FEATURES]
    is_reachable = bool(row["is_reachable"])
    error_message = str(row["error_message"] or "")
    checked = int(row["stylesheets_checked"] or 0)
    total = int(row["stylesheets_total"] or 0)
    html_status, css_status = _classify_tiers(is_reachable, error_message, checked, total)
    return {
        "scan_id": str(row["scan_id"] or ""),
        "scanned_at": row["scanned_at"],
        "is_reachable": is_reachable,
        "is_usable": is_reachable and not error_message,
        "error_message": error_message,
        "meta_color_scheme": row["meta_color_scheme"],
        "features": positive_features,
        "raw_features": raw_features,
        "override_properties": override_properties,
        "feature_sources": _copy_sources(_parse_json_dict(row["feature_sources"])),
        "theme_toggle_hints": sorted(set(_parse_json_list(row["theme_toggle_hints"]))),
        "override_signals": sorted(set(_parse_json_list(row["override_signals"]))),
        "design_systems": sorted(set(_parse_json_list(row["design_systems"]))),
        "stylesheets_checked": checked,
        "stylesheets_total": total,
        "html_tier_status": html_status,
        "css_tier_status": css_status,
        # Legacy schema lacks byte-truncation, per-CSS HTTP status, and version info.
        "completeness": "unknown_legacy",
        "detector_version": LEGACY_DETECTOR_VERSION,
    }


def _compute_legacy_union(observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Reproduce the pre-P0 undifferentiated union for series-break auditing."""
    merged_sources: dict[str, dict[str, int]] = {}
    raw_features: set[str] = set()
    theme_hints: set[str] = set()
    overrides: set[str] = set()
    design_systems: set[str] = set()
    is_reachable = False
    checked = 0
    total = 0

    for obs in observations:
        is_reachable = is_reachable or bool(obs["is_reachable"])
        raw_features.update(obs["raw_features"])
        theme_hints.update(obs["theme_toggle_hints"])
        overrides.update(obs["override_signals"])
        design_systems.update(obs["design_systems"])
        merged_sources = _merge_sources(merged_sources, obs["feature_sources"])
        checked = max(checked, int(obs["stylesheets_checked"]))
        total = max(total, int(obs["stylesheets_total"]))

    return {
        "is_reachable": is_reachable,
        "features": sorted(raw_features),
        "feature_sources": merged_sources,
        "theme_toggle_hints": sorted(theme_hints),
        "override_signals": sorted(overrides),
        "design_systems": sorted(design_systems),
        "stylesheets_checked": checked,
        "stylesheets_total": total,
    }


def _build_page_record(
    country_code: str,
    url: str,
    observations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Summarize ordered scan observations for one ``(country_code, url)`` key."""
    ordered = sorted(
        observations,
        key=lambda obs: (str(obs["scanned_at"] or ""), obs["scan_id"]),
    )
    latest_attempt = ordered[-1]
    usable = [obs for obs in ordered if obs["is_usable"]]
    latest_usable = usable[-1] if usable else None
    latest_attempt_usable = (
        latest_usable is not None
        and latest_attempt["scan_id"] == latest_usable["scan_id"]
    )
    if latest_attempt_usable:
        evidence_status = "current"
    elif latest_usable is not None:
        evidence_status = "stale_unconfirmed"
    else:
        evidence_status = "unreachable_no_prior_evidence"

    ever_seen = {
        "is_reachable": any(obs["is_reachable"] for obs in ordered),
        "features": sorted({f for obs in ordered for f in obs["features"]}),
        "override_properties": sorted(
            {p for obs in ordered for p in obs["override_properties"]}
        ),
        "theme_toggle_hints": sorted(
            {h for obs in ordered for h in obs["theme_toggle_hints"]}
        ),
        "override_signals": sorted(
            {s for obs in ordered for s in obs["override_signals"]}
        ),
        "design_systems": sorted(
            {d for obs in ordered for d in obs["design_systems"]}
        ),
        "attempt_count": len(ordered),
        "usable_observation_count": len(usable),
        "first_scanned": ordered[0]["scanned_at"],
        "last_usable_scanned": latest_usable["scanned_at"] if latest_usable else None,
    }

    return {
        "url": url,
        "country_code": country_code,
        "domain": _hostname_from_url(url),
        "evidence_status": evidence_status,
        "latest_attempt_usable": latest_attempt_usable,
        "is_reachable": latest_attempt["is_reachable"],
        "meta_color_scheme": latest_attempt["meta_color_scheme"],
        "features": list(latest_attempt["features"]),
        "override_properties": list(latest_attempt["override_properties"]),
        "feature_sources": latest_attempt["feature_sources"],
        "theme_toggle_hints": list(latest_attempt["theme_toggle_hints"]),
        "override_signals": list(latest_attempt["override_signals"]),
        "design_systems": list(latest_attempt["design_systems"]),
        "stylesheets_checked": latest_attempt["stylesheets_checked"],
        "stylesheets_total": latest_attempt["stylesheets_total"],
        "html_tier_status": latest_attempt["html_tier_status"],
        "css_tier_status": latest_attempt["css_tier_status"],
        "completeness": latest_attempt["completeness"],
        "detector_version": latest_attempt["detector_version"],
        "error_message": latest_attempt["error_message"],
        "last_scanned": latest_attempt["scanned_at"],
        "last_usable_scanned": ever_seen["last_usable_scanned"],
        "latest_attempt": latest_attempt,
        "latest_usable": latest_usable,
        "ever_seen": ever_seen,
        "legacy_union": _compute_legacy_union(ordered),
    }


def _load_page_records(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Return one history-aware record per ``(country_code, url)``.

    Rows are grouped without collapsing distinct observations into a single
    undifferentiated union, so every aggregate derives from exactly the same
    per-URL records carried in JSON ``by_url``.
    """
    rows = conn.execute(
        """
        SELECT scan_id, url, country_code, is_reachable, meta_color_scheme,
               features, feature_sources, theme_toggle_hints,
               override_signals, design_systems, stylesheets_checked,
               stylesheets_total, error_message, scanned_at
        FROM url_preference_results
        ORDER BY country_code, url, scanned_at ASC, scan_id ASC
        """
    ).fetchall()

    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key = (str(row["country_code"]), str(row["url"]))
        grouped[key].append(_normalize_row(row))

    return [
        _build_page_record(country_code, url, grouped[(country_code, url)])
        for country_code, url in sorted(grouped)
    ]


# ---------------------------------------------------------------------------
# Aggregation (all derived from the per-URL records in by_url)
# ---------------------------------------------------------------------------

def _aggregate_legacy_union(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute pre-P0 union totals for series-break comparison."""
    feature_counts: Counter[str] = Counter()
    adoption_counts: Counter[str] = Counter()
    for record in records:
        legacy = record["legacy_union"]
        for feature in legacy["features"]:
            feature_counts[feature] += 1
        for system in legacy["design_systems"]:
            adoption_counts[system] += 1

    return {
        "total_scanned": len(records),
        "total_reachable": sum(1 for r in records if r["legacy_union"]["is_reachable"]),
        "total_css_checked": sum(
            1 for r in records if r["legacy_union"]["stylesheets_checked"] > 0
        ),
        "total_with_signals": sum(1 for r in records if r["legacy_union"]["features"]),
        "total_with_override_risk": sum(
            1 for r in records if r["legacy_union"]["override_signals"]
        ),
        "total_with_design_system": sum(
            1 for r in records if r["legacy_union"]["design_systems"]
        ),
        "feature_counts": dict(feature_counts),
        "adoption_counts": dict(adoption_counts),
    }


def _aggregate(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Return latest-attempt, stale/unconfirmed, and ever-seen totals."""
    feature_counts: Counter[str] = Counter()
    ever_feature_counts: Counter[str] = Counter()
    adoption_counts: Counter[str] = Counter()
    ever_adoption_counts: Counter[str] = Counter()
    css_tier_counts: Counter[str] = Counter()

    for record in records:
        css_tier_counts[str(record["css_tier_status"])] += 1
        if record["latest_attempt_usable"]:
            for feature in record["features"]:
                feature_counts[feature] += 1
            for system in record["design_systems"]:
                adoption_counts[system] += 1
        ever = record["ever_seen"]
        for feature in ever["features"]:
            ever_feature_counts[feature] += 1
        for system in ever["design_systems"]:
            ever_adoption_counts[system] += 1

    usable_records = [r for r in records if r["latest_attempt_usable"]]
    stale_records = [r for r in records if r["evidence_status"] == "stale_unconfirmed"]
    unreachable_no_prior = [
        r for r in records if r["evidence_status"] == "unreachable_no_prior_evidence"
    ]

    return {
        "total_scanned": len(records),
        "total_reachable": sum(1 for r in records if r["is_reachable"]),
        "total_ever_reachable": sum(
            1 for r in records if r["ever_seen"]["is_reachable"]
        ),
        "total_latest_attempt_usable": len(usable_records),
        "total_stale_unconfirmed": len(stale_records),
        "total_unreachable_no_prior": len(unreachable_no_prior),
        "total_css_checked": sum(
            1 for r in usable_records if r["stylesheets_checked"] > 0
        ),
        "total_with_signals": sum(1 for r in usable_records if r["features"]),
        "total_stale_with_prior_signals": sum(
            1 for r in stale_records if r["latest_usable"] and r["latest_usable"]["features"]
        ),
        "total_ever_with_signals": sum(
            1 for r in records if r["ever_seen"]["features"]
        ),
        "total_with_override_risk": sum(
            1 for r in usable_records if r["override_signals"]
        ),
        "total_stale_with_prior_override_risk": sum(
            1
            for r in stale_records
            if r["latest_usable"] and r["latest_usable"]["override_signals"]
        ),
        "total_ever_with_override_risk": sum(
            1 for r in records if r["ever_seen"]["override_signals"]
        ),
        "total_with_design_system": sum(
            1 for r in usable_records if r["design_systems"]
        ),
        "total_ever_with_design_system": sum(
            1 for r in records if r["ever_seen"]["design_systems"]
        ),
        "css_tier_counts": dict(css_tier_counts),
        "feature_counts": dict(feature_counts),
        "ever_seen_feature_counts": dict(ever_feature_counts),
        "adoption_counts": dict(adoption_counts),
        "ever_seen_adoption_counts": dict(ever_adoption_counts),
    }


def _aggregate_by_country(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return per-country aggregates computed the same way as the total."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped[str(record["country_code"])].append(record)

    by_country: list[dict[str, Any]] = []
    for country_code in sorted(grouped):
        agg = _aggregate(grouped[country_code])
        agg["country_code"] = country_code
        by_country.append(agg)
    return by_country


def _registry_adoption(
    registry: DesignSystemRegistry,
    records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return curated entries with latest-attempt and ever-seen match counts."""
    adoption: list[dict[str, Any]] = []
    for system in registry.all_systems():
        pages_matched = sum(
            1
            for r in records
            if r["latest_attempt_usable"] and system.name in r["design_systems"]
        )
        ever_pages_matched = sum(
            1 for r in records if system.name in r["ever_seen"]["design_systems"]
        )
        adoption.append(
            {
                "name": system.name,
                "country_code": system.country_code,
                "type": system.type,
                "scope": system.scope,
                "url": system.url,
                "confidence": system.confidence,
                "needs_review": system.needs_review,
                "has_signatures": system.has_signatures,
                "adoption_signatures": list(system.adoption_signatures),
                "pages_matched": pages_matched,
                "ever_seen_pages_matched": ever_pages_matched,
            }
        )
    return adoption


def _write_csv(records: list[dict[str, Any]], csv_path: Path) -> None:
    """Write per-URL preference signals to a UTF-8 BOM CSV file.

    One row per URL; latest-attempt boolean columns support spreadsheet
    recomputation while ``ever_seen_*`` columns keep historical presence
    separate.
    """
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=_CSV_FIELDNAMES, lineterminator="\r\n")
    writer.writeheader()
    for record in records:
        features = set(record["features"])
        ever = record["ever_seen"]
        row: dict[str, Any] = {
            "country_code": record["country_code"],
            "url": record["url"],
            "domain": record["domain"],
            "evidence_status": record["evidence_status"],
            "latest_attempt_usable": int(bool(record["latest_attempt_usable"])),
            "is_reachable": int(bool(record["is_reachable"])),
            "html_tier_status": record["html_tier_status"],
            "css_tier_status": record["css_tier_status"],
            "completeness": record["completeness"],
            "detector_version": record["detector_version"],
            "meta_color_scheme": record["meta_color_scheme"] or "",
            "features": "|".join(sorted(features)),
            "override_properties": "|".join(record["override_properties"]),
            "override_signals": "|".join(record["override_signals"]),
            "design_systems": "|".join(record["design_systems"]),
            "theme_toggle_hints": "|".join(record["theme_toggle_hints"]),
            "stylesheets_checked": record["stylesheets_checked"],
            "stylesheets_total": record["stylesheets_total"],
            "error_message": record["error_message"],
            "last_scanned": record["last_scanned"] or "",
            "last_usable_scanned": record["last_usable_scanned"] or "",
            "ever_seen_features": "|".join(ever["features"]),
            "ever_seen_override_signals": "|".join(ever["override_signals"]),
            "attempt_count": ever["attempt_count"],
        }
        for feature in PREFERENCE_FEATURES:
            row[feature] = int(
                bool(record["latest_attempt_usable"]) and feature in features
            )
        row["forced-color-adjust-none"] = int(
            bool(record["latest_attempt_usable"]) and bool(record["override_signals"])
        )
        writer.writerow(row)
    # Write UTF-8 BOM so Excel opens the file correctly without an import wizard.
    csv_path.write_bytes(b"\xef\xbb\xbf" + buf.getvalue().encode("utf-8"))


# ---------------------------------------------------------------------------
# Markdown stats block builder
# ---------------------------------------------------------------------------

def _pct(num: int, denom: int) -> str:
    """Format *num*/*denom* as a percentage, or ``n/a`` when undefined."""
    return f"{num / denom * 100:.1f}%" if denom else "n/a"


def _summary_lines(
    summary: dict[str, Any],
    generated_at: str,
    total_available: int,
    last_scan: str | None,
    registry_coverage: dict[str, int],
) -> list[str]:
    """Return the headline coverage, freshness, and latest-attempt lines."""
    scanned = summary.get("total_scanned", 0)
    reachable = summary.get("total_reachable", 0)
    usable = summary.get("total_latest_attempt_usable", 0)
    stale = summary.get("total_stale_unconfirmed", 0)
    unreachable_new = summary.get("total_unreachable_no_prior", 0)
    lines = [
        _STATS_MARKER_START,
        "",
        f"_Stats as of {generated_at} | last scan: {(last_scan or '')[:10] or 'n/a'} "
        f"| schema: {REPORT_SCHEMA_VERSION}_",
        "",
        "**Browser user preferences and design-system adoption (latest attempt)**",
        "",
    ]
    if total_available > 0:
        lines.append(
            f"**{scanned:,}** of **{total_available:,}** available pages attempted "
            f"(**{_pct(scanned, total_available)}** corpus coverage)"
        )
    else:
        lines.append(f"**{scanned:,}** distinct pages attempted")

    lines += [
        f"**{reachable:,}** of **{scanned:,}** attempted pages were reachable on their latest attempt "
        f"(**{_pct(reachable, scanned)}**)",
        f"**{usable:,}** of **{scanned:,}** attempted pages have a usable latest observation "
        f"(**{_pct(usable, scanned)}**); **{stale:,}** are stale/unconfirmed "
        "(failed or errored latest attempt after prior usable evidence); "
        f"**{unreachable_new:,}** are unreachable with no prior usable evidence",
        f"**{summary.get('total_css_checked', 0):,}** of **{usable:,}** usable latest observations "
        f"had at least one stylesheet checked (**{_pct(summary.get('total_css_checked', 0), usable)}**; "
        "full-page completeness is `unknown_legacy`)",
        f"**{summary.get('total_with_signals', 0):,}** of **{usable:,}** usable latest observations "
        f"show at least one positive user-preference signal "
        f"(**{_pct(summary.get('total_with_signals', 0), usable)}**; "
        f"**{summary.get('total_ever_with_signals', 0):,}** ever seen across all scans)",
        f"Pages containing an explicit override candidate (`forced-color-adjust: none`) in their "
        f"latest usable observation: **{summary.get('total_with_override_risk', 0):,}** "
        f"(**{summary.get('total_stale_with_prior_override_risk', 0):,}** stale/unconfirmed with prior "
        f"candidate; **{summary.get('total_ever_with_override_risk', 0):,}** ever seen). "
        "Override evidence is a *risk signal* for manual review under EN 301 549 clause 9.7, "
        "not a confirmed failure and not counted as positive support.",
        f"Pages matching curated design-system HTML signatures in their latest usable observation: "
        f"**{summary.get('total_with_design_system', 0):,}** "
        f"(**{summary.get('total_ever_with_design_system', 0):,}** ever seen)",
        "",
        f"> Registry coverage: **{registry_coverage.get('with_adoption_signatures', 0)}** "
        f"of **{registry_coverage.get('total', 0)}** curated design-system entries "
        f"have confirmed adoption signatures "
        f"(**{registry_coverage.get('needs_review', 0)}** entries still need review). "
        "Systems without signatures cannot yet be measured for adoption.",
        "",
    ]
    return lines


def _feature_lines(summary: dict[str, Any]) -> list[str]:
    """Return the per-feature detection table separating latest and ever-seen."""
    feature_counts = summary.get("feature_counts", {})
    ever_counts = summary.get("ever_seen_feature_counts", {})
    usable = summary.get("total_latest_attempt_usable", 0)
    lines = [
        "---",
        "",
        "## Signals detected (latest usable attempt vs historical ever-seen)",
        "",
        "| Signal | Latest usable pages | % of usable latest | Ever-seen pages |",
        "|--------|--------------------:|-------------------:|----------------:|",
    ]
    for feature, label in _FEATURE_LABELS:
        count = feature_counts.get(feature, 0)
        ever = ever_counts.get(feature, 0)
        lines.append(f"| {label} | {count:,} | {_pct(count, usable)} | {ever:,} |")
    lines += [
        "",
        "Latest counts include only URLs whose newest scan attempt was reachable "
        "without page-level errors (`latest_attempt_usable`). Override property "
        "`forced-color-adjust` is excluded from positive signals. Ever-seen counts "
        "show historical presence across all stored scan rows and must not be read "
        "as current state. Attribution (HTML vs first-party CSS vs third-party CSS) "
        "is stored per observation in JSON `feature_sources`.",
    ]
    return lines


def _tier_lines(summary: dict[str, Any]) -> list[str]:
    """Return the CSS tier status breakdown table."""
    counts = summary.get("css_tier_counts", {})
    lines = [
        "",
        "---",
        "",
        "## CSS tier status (latest attempt)",
        "",
        "| Status | Pages |",
        "|--------|------:|",
    ]
    for key, label in _CSS_TIER_LABELS:
        lines.append(f"| {label} | {counts.get(key, 0):,} |")
    return lines


def _legacy_comparison_lines(
    summary: dict[str, Any],
    legacy: dict[str, Any],
) -> list[str]:
    """Return the series-break comparison against the pre-P0 union method."""
    lines = [
        "",
        "---",
        "",
        "## Series break: latest attempt vs legacy historical union",
        "",
        "Prior reports merged all scan rows per URL with logical OR, set union, "
        "and per-field maximums. That hid failed rescans and retained removed "
        "signals permanently. The table below keeps the legacy union calculation "
        "visible alongside the new latest-attempt metrics.",
        "",
        "| Metric | Latest usable attempt | Ever-seen | Legacy union (pre-P0) |",
        "|--------|----------------------:|----------:|----------------------:|",
        f"| Reachable | {summary.get('total_reachable', 0):,} | "
        f"{summary.get('total_ever_reachable', 0):,} | {legacy.get('total_reachable', 0):,} |",
        f"| CSS tier checked | {summary.get('total_css_checked', 0):,} | "
        "n/a | "
        f"{legacy.get('total_css_checked', 0):,} |",
        f"| Positive signal pages | {summary.get('total_with_signals', 0):,} | "
        f"{summary.get('total_ever_with_signals', 0):,} | {legacy.get('total_with_signals', 0):,} |",
        f"| Override candidate pages | {summary.get('total_with_override_risk', 0):,} | "
        f"{summary.get('total_ever_with_override_risk', 0):,} | "
        f"{legacy.get('total_with_override_risk', 0):,} |",
        f"| Design-system pages | {summary.get('total_with_design_system', 0):,} | "
        f"{summary.get('total_ever_with_design_system', 0):,} | "
        f"{legacy.get('total_with_design_system', 0):,} |",
    ]
    return lines


def _system_lines(adoption: list[dict[str, Any]]) -> list[str]:
    """Return the design-system registry + adoption table."""
    lines = [
        "",
        "---",
        "",
        "## Design systems and adoption",
        "",
        "| Design system | Country | Type | Signatures | Latest matched | Ever seen |",
        "|---------------|---------|------|-----------:|---------------:|----------:|",
    ]
    for entry in adoption:
        country = (
            country_code_to_display_name(entry["country_code"])
            if entry["country_code"]
            else "n/a"
        )
        sig = "yes" if entry["has_signatures"] else "not curated"
        review = " (needs review)" if entry["needs_review"] else ""
        lines.append(
            f"| [{entry['name']}]({entry['url']}){review} | {country} | "
            f"{entry['type']} | {sig} | {entry['pages_matched']:,} | "
            f"{entry['ever_seen_pages_matched']:,} |"
        )
    lines += [
        "",
        "**Latest matched** is the number of pages whose latest usable attempt "
        "contains that system's HTML adoption signatures (class prefixes, asset "
        "paths). **Ever seen** counts matches across any historical scan row. An "
        "empty signature list means adoption is not yet measurable for that entry. "
        "Registry source: "
        "[`data/design-systems.yaml`](https://github.com/mgifford/eu-plus-government-scans/blob/main/data/design-systems.yaml).",
    ]
    return lines


def _country_lines(
    by_country: list[dict[str, Any]],
    seed_counts: dict[str, int],
) -> list[str]:
    """Return the per-country breakdown table (latest attempt semantics)."""
    lines = [
        "",
        "---",
        "",
        "## User-preference signals by country (latest attempt)",
        "",
        "| Country | Attempted | Available | Usable latest | Stale | CSS checked | Signal pages | Signal % of usable | Override risk | Design-system pages |",
        "|---------|----------:|----------:|--------------:|------:|------------:|-------------:|-------------------:|--------------:|--------------------:|",
    ]
    totals: Counter[str] = Counter()
    for row in by_country:
        cc = row["country_code"]
        available = seed_counts.get(cc, 0)
        usable = row["total_latest_attempt_usable"]
        signal_pct = _pct(row["total_with_signals"], usable)
        lines.append(
            f"| {country_code_to_display_name(cc)} | {row['total_scanned']:,} | "
            f"{available:,} | {usable:,} | {row['total_stale_unconfirmed']:,} | "
            f"{row['total_css_checked']:,} | {row['total_with_signals']:,} | "
            f"{signal_pct} | {row['total_with_override_risk']:,} | "
            f"{row['total_with_design_system']:,} |"
        )
        for key in (
            "total_scanned",
            "total_latest_attempt_usable",
            "total_stale_unconfirmed",
            "total_css_checked",
            "total_with_signals",
            "total_with_override_risk",
            "total_with_design_system",
        ):
            totals[key] += row[key]

    signal_pct = _pct(totals["total_with_signals"], totals["total_latest_attempt_usable"])
    lines.append(
        f"| **Total** | **{totals['total_scanned']:,}** | "
        f"**{sum(seed_counts.values()):,}** | "
        f"**{totals['total_latest_attempt_usable']:,}** | "
        f"**{totals['total_stale_unconfirmed']:,}** | "
        f"**{totals['total_css_checked']:,}** | "
        f"**{totals['total_with_signals']:,}** | "
        f"**{signal_pct}** | **{totals['total_with_override_risk']:,}** | "
        f"**{totals['total_with_design_system']:,}** |"
    )
    return lines


def _build_stats_block(
    summary: dict[str, Any],
    legacy_summary: dict[str, Any],
    generated_at: str,
    total_available: int,
    by_country: list[dict[str, Any]],
    seed_counts: dict[str, int],
    adoption: list[dict[str, Any]],
    registry_coverage: dict[str, int],
    last_scan: str | None,
) -> str:
    """Return the full Markdown stats block to inject between the markers."""
    if not summary or not summary.get("total_scanned"):
        return (
            f"{_STATS_MARKER_START}\n\n"
            "_No scan data yet; stats update automatically after every scan run._\n\n"
            f"{_STATS_MARKER_END}"
        )

    lines = _summary_lines(
        summary, generated_at, total_available, last_scan, registry_coverage
    )
    lines += _feature_lines(summary)
    lines += _tier_lines(summary)
    lines += _legacy_comparison_lines(summary, legacy_summary)
    lines += _system_lines(adoption)
    lines += _country_lines(by_country, seed_counts)
    lines += [
        "",
        "---",
        "",
        "## How to read these numbers",
        "",
        _METHOD_NOTE,
        "",
        "Machine-readable results: "
        "[user-preferences-data.json](https://github.com/mgifford/eu-plus-government-scans/actions/workflows/generate-scan-progress.yml) "
        "(`by_url` carries `latest_attempt`, `latest_usable`, `ever_seen`, and "
        "`legacy_union` for every attempted URL so every aggregate above can be "
        "independently recomputed) and `user-preferences-data.csv` "
        "(same rows, one per URL, latest-attempt boolean columns plus historical "
        "ever-seen columns), both published as workflow artifacts.",
        "",
        "Integration design: [user-preferences-integration.md](user-preferences-integration.md).",
        "",
        _STATS_MARKER_END,
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_preference_report(
    db_path: Path,
    page_path: Path,
    data_path: Path,
    csv_path: Path,
    toon_seeds_dir: Path | None = None,
    registry_path: Path | None = None,
) -> bool:
    """Update *page_path* stats block and write the JSON and CSV data files.

    Args:
        db_path: Path to the SQLite metadata database.
        page_path: Path to the ``docs/user-preferences.md`` page.
        data_path: Output path for the JSON data file.
        csv_path: Output path for the CSV data file.
        toon_seeds_dir: Directory of ``*.toon`` seeds for coverage denominators.
        registry_path: Optional path to ``data/design-systems.yaml``.

    Returns:
        ``True`` on success, ``False`` when the markers are missing from
        *page_path* (the page is left unchanged in that case).
    """
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    registry = DesignSystemRegistry(registry_path)

    if not db_path.exists():
        records: list[dict[str, Any]] = []
    else:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        try:
            records = _load_page_records(conn)
        finally:
            conn.close()

    summary = _aggregate(records)
    legacy_summary = _aggregate_legacy_union(records)
    by_country = _aggregate_by_country(records)
    adoption = _registry_adoption(registry, records)
    registry_coverage = registry.coverage()
    last_scan = max(
        (str(r["last_scanned"]) for r in records if r["last_scanned"]),
        default=None,
    )

    seed_counts = count_toon_seed_urls(toon_seeds_dir) if toon_seeds_dir else {}
    total_available = sum(seed_counts.values())

    data_path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "generated_at": generated_at,
        "method": {
            "tiers": ["html", "css"],
            "detector_version": LEGACY_DETECTOR_VERSION,
            "features": list(PREFERENCE_FEATURES),
            "override_property": "forced-color-adjust: none",
            "history_semantics": (
                "Per-URL records separate latest_attempt, latest_usable, "
                "ever_seen, and legacy_union; headline summary uses "
                "latest_attempt_usable only."
            ),
            "interpretation": _METHOD_NOTE,
        },
        "summary": {
            **summary,
            "total_batches": _count_batches(db_path),
            "total_available": total_available,
            "last_scan": last_scan,
        },
        "legacy_union_summary": legacy_summary,
        "design_system_registry": {
            "coverage": registry_coverage,
            "entries": adoption,
        },
        "by_country": by_country,
        "by_url": records,
    }
    data_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Data file written: {data_path}")

    _write_csv(records, csv_path)
    print(f"CSV file written: {csv_path}")

    if not page_path.exists():
        print(f"User-preferences page not found: {page_path}", file=sys.stderr)
        return False

    content = page_path.read_text(encoding="utf-8")
    start_idx = content.find(_STATS_MARKER_START)
    end_idx = content.find(_STATS_MARKER_END)
    if start_idx == -1 or end_idx == -1:
        print(
            f"Stats markers not found in {page_path}. "
            f"Add {_STATS_MARKER_START!r} and {_STATS_MARKER_END!r} to the file.",
            file=sys.stderr,
        )
        return False

    new_block = _build_stats_block(
        summary,
        legacy_summary,
        generated_at,
        total_available,
        by_country,
        seed_counts,
        adoption,
        registry_coverage,
        last_scan,
    )
    new_content = (
        content[:start_idx]
        + new_block
        + content[end_idx + len(_STATS_MARKER_END):]
    )
    page_path.write_text(new_content, encoding="utf-8")
    print(f"User-preferences page updated: {page_path}")

    print("\n" + "=" * 60)
    print("USER-PREFERENCE STATS SUMMARY (LATEST ATTEMPT)")
    print("=" * 60)
    usable = summary["total_latest_attempt_usable"]
    print(
        f"Pages attempted     : {summary['total_scanned']:,}"
        + (
            f" / {total_available:,} available "
            f"({_pct(summary['total_scanned'], total_available)} coverage)"
            if total_available
            else ""
        )
    )
    print(f"Latest reachable    : {summary['total_reachable']:,}")
    print(f"Usable latest       : {usable:,}")
    print(f"Stale / unconfirmed : {summary['total_stale_unconfirmed']:,}")
    print(f"CSS tier checked    : {summary['total_css_checked']:,}")
    print(
        f"Signal pages (cur.) : {summary['total_with_signals']:,} "
        f"({_pct(summary['total_with_signals'], usable)} of usable latest)"
    )
    print(f"Signal pages (ever) : {summary['total_ever_with_signals']:,}")
    print(f"Override risk (cur.): {summary['total_with_override_risk']:,}")
    print(f"Design-system (cur.): {summary['total_with_design_system']:,}")
    print("=" * 60)
    return True


def _count_batches(db_path: Path) -> int:
    """Return the number of distinct scan batches in the database (0 if absent)."""
    if not db_path.exists():
        return 0
    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute(
            "SELECT COUNT(DISTINCT scan_id) FROM url_preference_results"
        ).fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description=(
            "Generate aggregate user-preference signal stats and update "
            "docs/user-preferences.md with a live stats block."
        )
    )
    parser.add_argument(
        "--page",
        help="Path to the user-preferences Markdown page "
             "(default: docs/user-preferences.md)",
        type=Path,
        default=Path("docs/user-preferences.md"),
    )
    parser.add_argument(
        "--data",
        help="Output path for the JSON data file "
             "(default: docs/user-preferences-data.json)",
        type=Path,
        default=Path("docs/user-preferences-data.json"),
    )
    parser.add_argument(
        "--csv",
        help="Output path for the CSV data file "
             "(default: docs/user-preferences-data.csv)",
        type=Path,
        default=Path("docs/user-preferences-data.csv"),
    )
    parser.add_argument(
        "--db",
        help="Database file path (overrides settings)",
        type=Path,
    )
    parser.add_argument(
        "--seeds-dir",
        help="Directory containing TOON seed files for scan coverage "
             "(default: data/toon-seeds/countries)",
        type=Path,
        default=Path("data/toon-seeds/countries"),
    )
    parser.add_argument(
        "--registry",
        help="Path to the design-system registry (default: data/design-systems.yaml)",
        type=Path,
        default=None,
    )

    args = parser.parse_args()

    if args.db:
        db_path = args.db
    else:
        settings = load_settings()
        db_path = Path(settings.metadata_db_url.replace("sqlite:///", ""))

    try:
        ok = generate_preference_report(
            db_path, args.page, args.data, args.csv, args.seeds_dir, args.registry
        )
        if not ok:
            sys.exit(1)
    except Exception as exc:
        print(f"Error generating user-preferences report: {exc}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
