"""Checkpointed, local-only sweep of existing public inventory URLs."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit
from uuid import uuid4

from src.lib.country_utils import country_filename_to_code, iter_seed_toon_files
from src.services.service_discovery import (
    AUTHENTICATION_HOSTS,
    MAX_BATCH,
    PROMPT_VERSION,
    LinkParser,
    PublicFetcher,
    Source,
    candidate_score,
    classification_outcome,
    hostname,
    inventory_audit_signals,
    inventory_match,
    links_from_observed_page,
    observed_metadata_links,
    pending_export,
    read_json,
    safe_url,
    sign_in_path,
    unknown_suggestion,
    write_json,
)


# Session processing and public review packet size are independent budgets.
MAX_SESSION_CANDIDATES = 1000


@dataclass(frozen=True)
class Seed:
    """An exact existing URL; never normalize unsafe URLs into another target."""

    url: str
    jurisdiction: str = "unknown"
    subnational: tuple[dict[str, str], ...] = ()
    is_root: bool = False

    @property
    def key(self) -> str:
        """Store a digest, not a raw unsafe seed URL, in the checkpoint."""
        return hashlib.sha256(self.url.encode()).hexdigest()


def load_seed(path: Path) -> tuple[str, list[Seed], dict[str, set[str]]]:
    """Read one canonical country file; schedule roots before other paths."""
    country = country_filename_to_code(path.stem)
    known: dict[str, set[str]] = {}
    entries: dict[str, Seed] = {}
    for domain in read_json(path)["domains"]:
        host = domain["canonical_domain"].lower()
        sub = tuple(item for item in domain.get("subnational", [])
                    if isinstance(item, dict) and isinstance(item.get("code"), str)
                    and isinstance(item.get("name"), str))
        jurisdiction = sub[0]["code"] if len(sub) == 1 else "unknown"
        for page in domain["pages"]:
            url = page["url"]
            known.setdefault(host, set()).add(url)
            entries.setdefault(url, Seed(url, jurisdiction, sub, page.get("is_root_page") is True))
    return country, sorted(entries.values(), key=lambda seed: (not seed.is_root, seed.url)), known


@dataclass
class Reviewed:
    """Prior explicit decisions, not a claim that every remaining seed is public."""

    excluded_hosts: set[str]
    excluded_urls: set[str]
    completed_urls: set[str]


def reviewed_decisions(path: Path, country: str) -> Reviewed:
    """Reuse published audit and discovery decisions; leave retest rows eligible."""
    result = Reviewed(set(), set(), set())
    for file in sorted(path.glob("*.json")):
        record = read_json(file)
        if record.get("country") != country:
            continue
        for decision in record.get("host_decisions", []):
            if decision.get("decision") in ("remove", "replace_with_public_entry"):
                host = decision.get("domain", "")
                if safe_url(f"https://{host}/") == f"https://{host}/" and hostname(f"https://{host}/") == host:
                    result.excluded_hosts.add(host)
        for url in record.get("removed_urls", []):
            if safe_url(url) == url:
                result.excluded_urls.add(url)
        for row in record.get("candidates", []):
            url = row.get("url")
            if not isinstance(url, str) or safe_url(url) != url:
                continue
            if row.get("audit_decision") == "retain":
                result.completed_urls.add(url)
            if row.get("review_status") == "rejected":
                result.excluded_urls.add(url)
                linked = row.get("linked_url", url)
                if isinstance(linked, str) and safe_url(linked) == linked:
                    result.excluded_urls.add(linked)
    return result


def is_excluded(url: str, decisions: Reviewed) -> bool:
    """Check only previously reviewed exclusions; never infer from a name."""
    return safe_url(url) == url and (url in decisions.excluded_urls
                                     or hostname(url) in decisions.excluded_hosts)


def explicit_authentication(url: str) -> bool:
    """Avoid knowingly requesting endpoints that exist for sign-in."""
    return hostname(url) in AUTHENTICATION_HOSTS or sign_in_path(urlsplit(url).path)


class SweepStore:
    """SQLite checkpoint; each completed URL and its candidates commit together."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY, country TEXT NOT NULL, created_at TEXT NOT NULL,
                inventory_count INTEGER NOT NULL, model TEXT, revision TEXT, reason TEXT
            );
            CREATE TABLE IF NOT EXISTS visits (
                country TEXT NOT NULL, seed_key TEXT NOT NULL, run_id TEXT NOT NULL,
                status TEXT NOT NULL, row_json TEXT, PRIMARY KEY(country, seed_key)
            );
            CREATE TABLE IF NOT EXISTS discoveries (
                country TEXT NOT NULL, url TEXT NOT NULL, run_id TEXT NOT NULL,
                row_json TEXT NOT NULL, PRIMARY KEY(country, url)
            );
            CREATE INDEX IF NOT EXISTS visit_run ON visits(run_id);
            CREATE INDEX IF NOT EXISTS discovery_run ON discoveries(run_id);
        """)

    def close(self) -> None:
        """Close the checkpoint database."""
        self.db.close()

    def check_mode(self, audit_only: bool) -> None:
        """Keep audit-only and discovery checkpoints separate to avoid lost opportunities."""
        modes = {row[0] for row in self.db.execute("SELECT DISTINCT model IS NULL FROM runs")}
        if modes and modes != {int(audit_only)}:
            raise ValueError("Use a separate checkpoint for audit-only and discovery runs")

    def completed(self, country: str) -> set[str]:
        """Return attempted seed digests, including failed and skipped attempts."""
        return {row[0] for row in self.db.execute("SELECT seed_key FROM visits WHERE country=?", (country,))}

    def seen_candidates(self, country: str) -> set[str]:
        """Avoid repeatedly classifying the same linked URL across runs."""
        return {row[0] for row in self.db.execute("SELECT url FROM discoveries WHERE country=?", (country,))}

    def seen_metadata(self, country: str) -> set[tuple[str, str]]:
        """Restore host/type allowances from prior completed audit rows.

        Older checkpoints have no metadata field and require no migration.
        """
        seen = set()
        for (raw,) in self.db.execute(
            "SELECT row_json FROM visits WHERE country=? AND row_json IS NOT NULL",
            (country,),
        ):
            seen.update(metadata_keys(json.loads(raw)))
        return seen

    def start(self, country: str, inventory_count: int, model: str | None, revision: str | None) -> str:
        """Create a recoverable session with a unique, path-safe identifier."""
        now = datetime.now(timezone.utc)
        run_id = f"{now:%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}"
        with self.db:
            self.db.execute("INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, NULL)",
                            (run_id, country, now.isoformat(), inventory_count, model, revision))
        return run_id

    def record(self, country: str, seed: Seed, run_id: str, status: str,
               row: dict[str, Any] | None, candidates: list[dict[str, Any]]) -> None:
        """Do not checkpoint a half-completed URL or lose its discovery evidence."""
        with self.db:
            self.db.execute("INSERT INTO visits VALUES (?, ?, ?, ?, ?)",
                            (country, seed.key, run_id, status, json.dumps(row) if row else None))
            self.db.executemany("INSERT OR IGNORE INTO discoveries VALUES (?, ?, ?, ?)", [
                (country, candidate["url"], run_id, json.dumps(candidate)) for candidate in candidates
            ])

    def finish(self, run_id: str, reason: str) -> None:
        """Record why the run stopped; an abrupt kill leaves it recoverable."""
        with self.db:
            self.db.execute("UPDATE runs SET reason=? WHERE id=?", (reason, run_id))

    def run_info(self, run_id: str) -> tuple[str, str, str, int, str | None, str | None, str | None]:
        """Resolve an explicit run identifier or the most recent session."""
        if run_id == "latest":
            row = self.db.execute("SELECT * FROM runs ORDER BY created_at DESC LIMIT 1").fetchone()
        else:
            row = self.db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None:
            raise ValueError("No such sweep session")
        return tuple(row)

    def recent(self) -> list[tuple[Any, ...]]:
        """List recent sessions and their committed attempt/candidate counts."""
        return self.db.execute("""
            SELECT id, country, reason,
                   (SELECT count(*) FROM visits WHERE run_id=runs.id),
                   (SELECT count(*) FROM discoveries WHERE run_id=runs.id)
              FROM runs ORDER BY created_at DESC LIMIT 10
        """).fetchall()


def pending_seeds(seeds: list[Seed], country: str, store: SweepStore,
                  decisions: Reviewed) -> list[Seed]:
    """Resume by exact URL identity, not offset in a changing seed file."""
    completed = store.completed(country)
    return [seed for seed in seeds if seed.key not in completed
            and seed.url not in decisions.completed_urls and not is_excluded(seed.url, decisions)]


def select_country(toon_dir: Path, reviews: Path, country: str | None,
                   store: SweepStore) -> tuple[str, list[Seed], list[Seed], dict[str, set[str]], Reviewed] | None:
    """Choose one requested or the next incomplete country automatically."""
    files = iter_seed_toon_files(toon_dir)
    if country:
        files = [path for path in files if country_filename_to_code(path.stem) == country]
        if not files:
            raise ValueError("Unknown seed country")
    for path in files:
        code, seeds, known = load_seed(path)
        decisions = reviewed_decisions(reviews, code)
        pending = pending_seeds(seeds, code, store, decisions)
        if pending or country:
            return code, seeds, pending, known, decisions
    return None


def progress_summary(toon_dir: Path, reviews: Path, store: SweepStore) -> list[tuple[str, int, int]]:
    """Summarize current distinct seed URLs and remaining attempts by country."""
    result = []
    for path in iter_seed_toon_files(toon_dir):
        country, seeds, _ = load_seed(path)
        pending = pending_seeds(seeds, country, store, reviewed_decisions(reviews, country))
        result.append((country, len(seeds), len(pending)))
    return result


def audit_row(country: str, url: str, target: dict[str, Any],
              signals: list[str]) -> dict[str, Any]:
    """Build the existing audit review contract without approving any action."""
    return {"country": country, "domain": hostname(url), "url": url, "source_url": url,
            "linked_url": url, "target": target, "audit_signals": signals,
            "review_status": "pending", "verified_public_url": False}


def metadata_keys(row: dict[str, Any]) -> set[tuple[str, str]]:
    """Identify recorded metadata allowances by exact source host and kind."""
    host = hostname(row["url"])
    return {
        (host, link["kind"])
        for link in row.get("metadata_links", [])
    }


def select_metadata_links(
    source_url: str, links: list[dict[str, Any]],
    seen: set[tuple[str, str]],
) -> list[dict[str, Any]]:
    """Record at most one link per kind on a source host over all sessions."""
    host = hostname(source_url)
    selected = {}
    for link in links:
        kind = link["kind"]
        if (host, kind) not in seen and kind not in selected:
            selected[kind] = link
    return list(selected.values())


def discover_links(source: Source, page: LinkParser, known: dict[str, set[str]], known_urls: set[str],
                   seen: set[str], decisions: Reviewed, limit: int,
                   *, metadata_urls: set[str] | None = None) -> list[dict[str, Any]]:
    """Rank link-specific suggestions, excluding known and metadata URLs."""
    if metadata_urls is None:
        metadata_urls = {link["url"] for link in observed_metadata_links(source, page)}
    unique = {}
    for row in links_from_observed_page(source, page):
        url = row["url"]
        if (url in known_urls or url in seen or url in metadata_urls
                or is_excluded(url, decisions) or explicit_authentication(url)):
            continue
        previous = unique.get(url)
        if previous is None or candidate_score(row) > candidate_score(previous):
            unique[url] = row
    chosen = _sample_ranked_links(source.url, list(unique.values()), known, limit)
    for row in chosen:
        if row["domain"] != hostname(source.url):
            row.update(source_jurisdiction=row["jurisdiction"], jurisdiction="unknown", subnational=[])
        row.update(linked_url=row["url"], target={"status": "not_allowlisted"},
                   inventory_match=inventory_match(row, known))
    return chosen


def _sample_ranked_links(
    source_url: str, rows: list[dict[str, Any]],
    known: dict[str, set[str]], limit: int,
) -> list[dict[str, Any]]:
    """Prefer substantive services, sampling a small stable share of unknown links.

    Host novelty breaks relevance ties; distinct paths on the same portal
    can both be valuable. One exploratory slot on limit/5 of source pages
    approximates a 20% share for limits of 2–5, if eligible links exist.
    """
    scored = [(candidate_score(row), row) for row in rows]
    ranked = sorted(
        scored,
        key=lambda item: (item[0][:-1], item[1]["domain"] not in known,
                          item[0][-1], item[1]["url"]),
        reverse=True,
    )
    picked = ranked[:limit]
    for _, row in picked:
        row["ranking_selection"] = "ranked"
    # Never replace the first choice, or add another exploratory slot when a
    # substantive unmatched link is already among the highest-ranked choices.
    slot = int.from_bytes(hashlib.sha256(source_url.encode()).digest()[:4], "big") % 5
    if len(picked) < 2 or slot >= limit or any(
        score[0] and not score[1] and score[2] for score, _ in picked
    ):
        return [row for _, row in picked]
    for score, row in ranked[limit:]:
        if score[0] and not score[1] and score[2]:
            row["ranking_selection"] = "exploration"
            picked[-1] = (score, row)
            break
    return [row for _, row in picked]


def line(value: str, limit: int = 200) -> str:
    """Keep terminal output single-line and strip untrusted control characters."""
    return "".join(char if char.isprintable() else " " for char in value)[:limit]


@dataclass(frozen=True)
class Limits:
    """Explicit soft time, page and candidate limits for a review session."""

    minutes: int
    max_urls: int
    max_candidates: int
    per_page: int


def sweep(country: str, seeds: list[Seed], pending: list[Seed], known: dict[str, set[str]],
          decisions: Reviewed, store: SweepStore, fetcher: PublicFetcher,
          classify: Callable[[dict[str, Any]], dict[str, Any]] | None, run_id: str,
          limits: Limits, emit: Callable[[str], None] = print) -> str:
    """Process a bounded session with checkpointed results and human-readable output."""
    stop_at = time.monotonic() + limits.minutes * 60
    known_urls = {seed.url for seed in seeds}
    seen = store.seen_candidates(country)
    seen_metadata = store.seen_metadata(country)
    counts: Counter[str] = Counter()
    outcomes: Counter[str] = Counter()
    submitted = 0
    metadata_count = 0
    reason = "error; last complete URL saved"
    try:
        for index, seed in enumerate(pending, 1):
            if time.monotonic() >= stop_at or index > limits.max_urls:
                reason = "time limit" if time.monotonic() >= stop_at else "URL limit"
                break
            if classify and submitted >= limits.max_candidates:
                reason = "candidate limit"
                break
            prefix = f"[{country} {len(seeds) - len(pending) + index}/{len(seeds)}]"
            emit(f"{prefix} Checking {line(seed.url) if safe_url(seed.url) == seed.url else '(unsafe URL omitted)'}")
            row, proposals, status = process_seed(country, seed, known, known_urls, seen, decisions,
                                                  fetcher, classify, min(limits.per_page, limits.max_candidates - submitted),
                                                  stop_at, emit, seen_metadata=seen_metadata)
            store.record(country, seed, run_id, status, row, proposals)
            seen.update(candidate["url"] for candidate in proposals)
            submitted += len(proposals)
            outcomes.update(classification_outcome(candidate) for candidate in proposals)
            if row:
                seen_metadata.update(metadata_keys(row))
                metadata_count += len(row.get("metadata_links", []))
            counts[status] += 1
            emit(f"  {status.replace('_', ' ')}; {len(proposals)} candidate(s); checkpoint saved")
        else:
            reason = "country complete"
    except KeyboardInterrupt:
        reason = "interrupted; last complete URL saved"
    finally:
        store.finish(run_id, reason)
    emit(f"Stopped: {reason}. {sum(counts.values())} URLs checkpointed, {submitted} suggestions.")
    emit(f"  Metadata link observations (not fetched): {metadata_count}")
    for status, count in sorted(counts.items()):
        emit(f"  {status.replace('_', ' ')}: {count}")
    if outcomes:
        emit("  Classification outcomes:")
        for outcome, count in sorted(outcomes.items()):
            emit(f"    {outcome.replace('_', ' ')}: {count}")
    return reason


def process_seed(country: str, seed: Seed, known: dict[str, set[str]], known_urls: set[str],
                 seen: set[str], decisions: Reviewed, fetcher: PublicFetcher,
                 classify: Callable[[dict[str, Any]], dict[str, Any]] | None, candidate_limit: int,
                 stop_at: float, emit: Callable[[str], None], *,
                 seen_metadata: set[tuple[str, str]] | None = None,
                 ) -> tuple[dict[str, Any] | None, list[dict[str, Any]], str]:
    """Check precisely one safe seed, then classify link evidence without extra fetches."""
    url = seed.url
    if safe_url(url) != url:
        return None, [], "skipped_unsafe_url"
    if explicit_authentication(url):
        return audit_row(country, url, {"status": "not_checked"}, ["explicit_authentication_endpoint"]), [], "skipped_auth_endpoint"
    # Automatically approved scope is exactly this existing seed host, not
    # an arbitrary linked hostname or even a different seed's host.
    fetcher.allowed_hosts = {hostname(url)}
    target, page = fetcher.observe_once(url)
    signals = inventory_audit_signals(url, target, known_urls)
    row = audit_row(country, url, target, signals)
    if target.get("title"):
        emit(f"  Page: {line(target['title'])} [{target.get('language') or 'language unknown'}]")
    if signals:
        emit("  Observations: " + ", ".join(signal.replace("_", " ") for signal in signals))
    redirect = target.get("redirect_target") or target.get("redirect_host_hint")
    if redirect:
        emit(f"  Redirect (not followed): {line(redirect)}")
    risky = {"password_field_observed", "sign_in_title_hint", "internal_audience_hint", "possible_parked_page"}
    if page is None or risky.intersection(signals):
        return row, [], target["status"]
    source = Source(url, country, seed.jurisdiction, seed.subnational)
    metadata = observed_metadata_links(source, page)
    row["metadata_links"] = select_metadata_links(url, metadata, seen_metadata or set())
    if metadata:
        emit(f"  Metadata: {len(metadata)} statement/policy link(s); not fetched or classified")
        for link in row["metadata_links"]:
            emit(f"    {link['kind'].replace('_', ' ')}: {line(link['url'])}")
        skipped = len(metadata) - len(row["metadata_links"])
        if skipped:
            emit(f"    {skipped} additional link(s) outside the host/type allowance")
    if not classify or candidate_limit <= 0:
        return row, [], target["status"]
    proposals = []
    for candidate in discover_links(
        source, page, known, known_urls, seen, decisions, candidate_limit,
        metadata_urls={link["url"] for link in metadata},
    ):
        if time.monotonic() >= stop_at:
            # Keep unclassified link evidence rather than lose the last page's
            # opportunities when the soft deadline arrives mid-page.
            suggestion = unknown_suggestion("deadline_not_attempted")
        else:
            emit(f"  Assessing link: {line(candidate['url'])} ({line(candidate['anchor_text'], 100)})")
            suggestion = classify(candidate)
        candidate.update(suggestion, public_access="unknown", review_status="pending",
                         verified_public_url=False, review_note="")
        proposals.append(candidate)
        events = ", ".join(candidate.get("life_events", [])) or "unclassified"
        emit(f"    Suggestion: {line(candidate.get('site_type', 'unknown'))}; {line(events)}; "
             f"{line(candidate.get('priority', 'unknown'))}; destination not fetched")
        emit(f"    Classification outcome: {classification_outcome(candidate)}")
        if candidate.get("evidence_en"):
            emit(f"    English evidence suggestion: {line(candidate['evidence_en'])}")
    return row, proposals, target["status"]


def export_run(store: SweepStore, requested: str, output: Path, *, sanitized: bool = True) -> list[Path]:
    """Write recoverable, country-scoped packets of at most 100 records."""
    run_id, country, created, inventory_count, model, revision, _ = store.run_info(requested)
    visits = store.db.execute("SELECT status, row_json FROM visits WHERE run_id=? ORDER BY rowid", (run_id,)).fetchall()
    discoveries = [json.loads(row[0]) for row in store.db.execute(
        "SELECT row_json FROM discoveries WHERE run_id=? ORDER BY rowid", (run_id,))]
    packets = []
    prefix = f"{country.lower()}-{run_id}"
    for offset in range(0, len(visits), MAX_BATCH):
        group = visits[offset:offset + MAX_BATCH]
        rows = [json.loads(raw) for _, raw in group if raw]
        packets.append((f"{prefix}-audit-{offset // MAX_BATCH + 1:03}.json", {
            "schema_version": 1, "kind": "inventory_audit", "country": country, "created_at": created,
            "candidates": rows, "audit_scope": {"inventory_urls": inventory_count,
                "selected_urls": len(group), "limit": MAX_BATCH,
                "inspected_urls": sum(status not in ("skipped_unsafe_url", "skipped_auth_endpoint") for status, _ in group),
                "skipped_unsafe_urls": sum(status == "skipped_unsafe_url" for status, _ in group),
                "selected_hosts": sorted({row["domain"] for row in rows})},
            "audit_summary": dict(Counter(signal for row in rows for signal in row["audit_signals"])),
        }))
    for offset in range(0, len(discoveries), MAX_BATCH):
        packets.append((f"{prefix}-discovery-{offset // MAX_BATCH + 1:03}.json", {
            "schema_version": 2, "country": country, "created_at": created, "model": model,
            "model_revision": revision, "prompt_version": PROMPT_VERSION,
            "candidates": discoveries[offset:offset + MAX_BATCH], "source_observations": {},
        }))
    paths = [output / filename for filename, _ in packets]
    if any(path.exists() for path in paths):
        raise ValueError("Export would overwrite existing packets; choose a different directory")
    for path, (_, packet) in zip(paths, packets, strict=True):
        write_json(path, pending_export(packet) if sanitized else packet)
    return paths
