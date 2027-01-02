"""Discover public-service links using an optional local llama.cpp model."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from src.lib.country_utils import country_code_to_filename
from src.services.service_discovery import (
    DEFAULT_HTML_KIB,
    DEFAULT_PATHS_PER_HOST,
    MAX_HTML_KIB,
    LIFE_EVENTS,
    MAX_BATCH,
    PROMPT_VERSION,
    PublicFetcher,
    Source,
    approved_rows,
    audit_inventory,
    cache_key,
    candidates_from_sources,
    classify,
    classification_outcome,
    hostname,
    inspect_candidate,
    review_summary,
    inventory_review_coverage,
    promote,
    pending_export,
    read_json,
    safe_url,
    write_json,
)

REGISTRY = Path("data/discovery/service_sources.json")
TOON_DIR = Path("data/toon-seeds")
LOCAL_DIR = Path(".local-discovery")
ENDPOINT = "http://127.0.0.1:8080/v1"


def bounded(value: str) -> int:
    """Parse a positive integer no greater than the batch limit."""
    number = int(value)
    if not 1 <= number <= MAX_BATCH:
        raise argparse.ArgumentTypeError("must be between 1 and 100")
    return number


def load_sources(path: Path, country: str, jurisdiction: str | None,
                 life_event: str | None = None) -> list[Source]:
    """Select explicitly curated source URLs for one country."""
    sources = []
    for row in read_json(path)["sources"]:
        if row["country"] != country or (jurisdiction and row["jurisdiction"] != jurisdiction):
            continue
        if life_event and life_event not in row.get("life_events", []):
            continue
        url = row["url"]
        if safe_url(url) != url:
            raise ValueError(f"Unsafe or noncanonical source URL: {url}")
        sources.append(Source(url, country, row["jurisdiction"], tuple(row.get("subnational", []))))
    if not sources:
        raise ValueError("No matching curated sources; extend the registry explicitly")
    return sources


def existing_inventory(country: str) -> dict[str, set[str]]:
    """Read the selected country seed file without altering it."""
    stem = country_code_to_filename(country)
    seed = read_json(TOON_DIR / "countries" / f"{stem}.toon")
    return {entry["canonical_domain"].lower(): {page["url"] for page in entry["pages"]}
            for entry in seed["domains"]}


def api_headers() -> dict[str, str]:
    """Read the local router key from a file, never logs or command-line arguments."""
    path = Path(os.environ.get("LLAMA_API_KEY_FILE", "~/.config/llama/api-key")).expanduser()
    if not path.is_file():
        return {}
    key = path.read_text(encoding="utf-8").strip()
    return {"Authorization": f"Bearer {key}"} if key else {}


def verify_model(client: httpx.Client, model: str) -> None:
    """Fail before discovery when the local router or requested alias is unavailable."""
    response = client.get(f"{ENDPOINT}/models")
    response.raise_for_status()
    if model not in {entry["id"] for entry in response.json()["data"]}:
        raise ValueError("Requested model alias not found on the local router")


def exclude_reviewed(paths: list[Path], country: str) -> set[str]:
    """Exclude decided URLs and their original linked URLs, never entire hosts."""
    excluded = set()
    for path in paths:
        review = read_json(path)
        if review["country"] != country:
            raise ValueError("Exclusion review belongs to a different country")
        for row in review["candidates"]:
            if row.get("review_status") in ("approved", "rejected"):
                excluded.add(row["url"])
                if row.get("linked_url"):
                    excluded.add(row["linked_url"])
    return excluded


def replay_candidates(path: Path, country: str, limit: int) -> list[dict[str, Any]]:
    """Re-evaluate the exact old cohort, without reusing its classifications."""
    previous = read_json(path)
    if previous["country"] != country:
        raise ValueError("Replay must belong to the same country")
    rows = []
    for old in previous["candidates"][:limit]:
        url = old.get("linked_url", old["url"])
        if safe_url(url) != url or safe_url(old["source_url"]) != old["source_url"]:
            raise ValueError("Unsafe replay URL")
        if old["country"] != country:
            raise ValueError("Replay contains another country")
        row = {key: old[key] for key in ("country", "jurisdiction", "subnational",
                                        "source_url", "source_title", "anchor_text")}
        row.update(url=url, domain=hostname(url))
        for key in ("source_root_url", "source_depth", "link_in_navigation",
                    "source_language", "source_language_alternates", "source_machine_translation_signals"):
            if key in old:
                row[key] = old[key]
        rows.append(row)
    return rows


def approved_target_hosts(args: argparse.Namespace) -> set[str]:
    """Require explicit target allowlisting and terms confirmation."""
    if args.target_host and not args.confirm_target_terms:
        raise ValueError("Confirm target terms before fetching approved targets")
    result = set()
    for host in args.target_host:
        url = f"https://{host}/"
        if safe_url(url) != url or hostname(url) != host:
            raise ValueError("Target hosts must be exact normalized hostnames")
        result.add(host)
    return result


def classify_candidates(rows: list[dict[str, Any]], args: argparse.Namespace,
                        client: httpx.Client, cache_file: Path) -> None:
    """Classify sequentially and cache only validated evidence-based suggestions."""
    cache: dict[str, Any] = read_json(cache_file) if cache_file.exists() else {}
    for row in rows:
        key = cache_key(f"{args.model}:{args.model_revision}", row)
        if key not in cache:
            suggestion = classify(client, ENDPOINT, args.model, row)
            if classification_outcome(suggestion) == "classified":
                cache[key] = suggestion
                write_json(cache_file, cache)
        else:
            suggestion = dict(cache[key])
            # An old duration was not a new inference measurement.
            suggestion.pop("classification_elapsed_ms", None)
            suggestion["classification_cache_hit"] = True
            suggestion["classification_outcome"] = classification_outcome(suggestion)
        row.update(suggestion)
        if row["target"]["status"] != "fetched":
            row["public_access"] = "unknown"
        row.update(review_status="pending", verified_public_url=False, review_note="")


def stage(args: argparse.Namespace) -> None:
    """Collect, optionally inspect and classify links; never write TOON seeds."""
    if not args.confirm_source_terms:
        raise ValueError("Review source terms for automated and AI-assisted use, then pass --confirm-source-terms")
    if args.output.exists():
        raise ValueError("Review file exists; choose a different --output to preserve it")
    if args.from_review and (args.life_event or args.jurisdiction or args.exclude_review):
        raise ValueError("Replay cannot be combined with source-selection or exclusion flags")
    known = existing_inventory(args.country)
    hosts = approved_target_hosts(args)
    source_observations = {}
    with httpx.Client(timeout=60, headers=api_headers(), trust_env=False, follow_redirects=False) as model_client:
        verify_model(model_client, args.model)
        with httpx.Client(timeout=15, trust_env=False, follow_redirects=False) as web_client:
            fetcher = PublicFetcher(web_client, hosts, max_html_kib=args.max_html_kib)
            if args.from_review:
                rows = replay_candidates(args.from_review, args.country, args.limit)
            else:
                sources = load_sources(args.registry, args.country, args.jurisdiction, args.life_event)
                excluded = exclude_reviewed(args.exclude_review, args.country)
                source_fetcher = PublicFetcher(
                    web_client, {hostname(source.url) for source in sources},
                    max_html_kib=args.max_html_kib,
                )
                rows = candidates_from_sources(
                    sources, source_fetcher, args.max_pages, args.limit, set(known),
                    existing_urls={url for urls in known.values() for url in urls},
                    paths_per_host=args.paths_per_host, life_event=args.life_event,
                    excluded_urls=excluded,
                )
                source_observations = source_fetcher.observations
                fetcher.last_request = source_fetcher.last_request
            for row in rows:
                inspect_candidate(row, fetcher, known)
        classify_candidates(rows, args, model_client, LOCAL_DIR / "classification-cache.json")
    review = {
        "schema_version": 2, "country": args.country, "jurisdiction": args.jurisdiction,
        "created_at": datetime.now(timezone.utc).isoformat(), "model": args.model,
        "model_revision": args.model_revision, "prompt_version": PROMPT_VERSION,
        "candidates": rows, "source_observations": source_observations,
        "replay": bool(args.from_review), "source_life_event": args.life_event,
        "discovery_limits": {"max_pages": args.max_pages, "limit": args.limit,
                             "paths_per_host": args.paths_per_host, "max_html_kib": args.max_html_kib},
        "summary": batch_summary(rows, source_observations),
    }
    write_json(args.output, review)
    print(f"Staged {len(rows)} candidates in {args.output}; no TOON files changed.")
    print(json.dumps(review["summary"], indent=2))
    if not args.from_review and not any(status == "fetched" for status in source_observations.values()):
        print("No sources fetched successfully; inspect source_observations.")


def batch_summary(rows: list[dict[str, Any]], observations: dict[str, str]) -> dict[str, Any]:
    """Report source failures separately from candidate evidence and review gaps."""
    summary = review_summary(rows)
    summary["source_status"] = dict(Counter(observations.values()))
    return summary


def report_review(path: Path) -> None:
    """Summarize pending decisions and cumulative reviewed inventory evidence."""
    review = read_json(path)
    if review.get("kind") in ("inventory_audit", "pending_inventory_audit"):
        print(json.dumps({"scope": review.get("audit_scope", {}),
                          "signals": review.get("audit_summary", {})}, indent=2))
        return
    country = review["country"]
    summary = batch_summary(review["candidates"], review.get("source_observations", {}))
    known = existing_inventory(country)
    evidence = []
    for record in sorted(Path("data/discovery/reviews").glob("*.json")):
        published = read_json(record)
        if published.get("country") == country:
            evidence.extend(published["candidates"])
    summary["inventory_review_coverage"] = inventory_review_coverage(
        evidence, {url for urls in known.values() for url in urls},
        jurisdiction=review.get("jurisdiction"),
    )
    print(json.dumps(summary, indent=2))


def html_kib(value: str) -> int:
    """Parse an explicit bounded decoded-HTML budget in KiB."""
    number = int(value)
    if not 1 <= number <= MAX_HTML_KIB:
        raise argparse.ArgumentTypeError(f"must be between 1 and {MAX_HTML_KIB}")
    return number


def run_inventory_audit(args: argparse.Namespace) -> None:
    """Inspect existing URLs offline from the model; write a local audit only."""
    if args.output.exists() or args.output.suffix != ".json":
        raise ValueError("Choose a new JSON audit path")
    hosts = approved_target_hosts(args)
    if not hosts or len(hosts) > MAX_BATCH:
        raise ValueError("Explicitly select up to 100 audit hostnames")
    with httpx.Client(timeout=15, trust_env=False, follow_redirects=False) as client:
        fetcher = PublicFetcher(client, hosts, max_html_kib=args.max_html_kib)
        audit = audit_inventory(args.country, existing_inventory(args.country), fetcher, args.limit, args.offset)
    audit["created_at"] = datetime.now(timezone.utc).isoformat()
    write_json(args.output, audit)
    print(f"Inventory audit written to {args.output}. No seed changes.")
    print(json.dumps({"scope": audit["audit_scope"], "signals": audit["audit_summary"]}, indent=2))


def apply_review(args: argparse.Namespace) -> None:
    """Preview or apply explicitly reviewed changes to one existing country."""
    review = read_json(args.review)
    country = review["country"]
    rows = approved_rows(review, country)
    summary = promote(review, country, TOON_DIR, apply=args.apply)
    print(f'{"Applied" if args.apply else "Preview"}: {summary}')
    if args.apply and summary["new_pages"]:
        # An auditable, compact record of only the reviewed additions; never raw HTML.
        evidence = {
            "schema_version": review.get("schema_version", 1), "country": country, "model": review.get("model"),
            "model_revision": review.get("model_revision"), "prompt_version": review.get("prompt_version"),
            "created_at": review.get("created_at"), "candidates": rows,
        }
        digest = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()[:16]
        path = Path("data/discovery/reviews") / f"{country.lower()}-{digest}.json"
        write_json(path, evidence)
        print(f"Review evidence: {path}. Inspect git diff before committing.")


def parse_args() -> argparse.Namespace:
    """Define the opt-in commands and bounded discovery controls."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    discover = commands.add_parser("stage", help="Stage candidates using the local model")
    discover.add_argument("--country", required=True, help="Repository country code, e.g. ICELAND")
    discover.add_argument("--jurisdiction", help="Optional source jurisdiction, e.g. CA-ON")
    discover.add_argument("--registry", type=Path, default=REGISTRY)
    discover.add_argument("--model", default="small", choices=("small", "large"))
    discover.add_argument("--model-revision", required=True, help="Model filename or revision for cache invalidation")
    discover.add_argument("--limit", type=bounded, default=100)
    discover.add_argument("--max-pages", type=bounded, default=20)
    discover.add_argument("--paths-per-host", type=bounded, default=DEFAULT_PATHS_PER_HOST,
                          help="Maximum candidate URLs per hostname (default: %(default)s)")
    discover.add_argument("--max-html-kib", type=html_kib, default=DEFAULT_HTML_KIB,
                          help="Decoded HTML byte cap in KiB (default: %(default)s; max: 4096)")
    discover.add_argument("--exclude-review", type=Path, action="append", default=[])
    discover.add_argument("--from-review", type=Path, help="Reclassify the same cohort from an earlier review")
    discover.add_argument("--life-event", choices=LIFE_EVENTS, help="Select curated sources for one life event")
    discover.add_argument("--target-host", action="append", default=[], help="Exact approved target hostname; repeat for more")
    discover.add_argument("--confirm-target-terms", action="store_true", help="Confirm permitted automated/AI use of target hosts")
    discover.add_argument("--output", type=Path, required=True)
    discover.add_argument("--confirm-source-terms", action="store_true")
    audit = commands.add_parser("audit", help="Inspect existing inventory URLs for redirect and access signals")
    audit.add_argument("--country", required=True)
    audit.add_argument("--target-host", action="append", required=True,
                       help="Explicit exact hostname to audit or follow; repeat for more")
    audit.add_argument("--confirm-target-terms", action="store_true")
    audit.add_argument("--limit", type=bounded, default=25)
    audit.add_argument("--offset", type=int, default=0, help="Offset in sorted matched inventory URLs")
    audit.add_argument("--max-html-kib", type=html_kib, default=DEFAULT_HTML_KIB)
    audit.add_argument("--output", type=Path, required=True)
    review = commands.add_parser("promote", help="Preview or apply one reviewed batch")
    review.add_argument("--review", type=Path, required=True)
    review.add_argument("--apply", action="store_true", help="Write local TOON changes; never push")
    export = commands.add_parser("export", help="Export bounded pending proposals for a draft PR")
    export.add_argument("--review", type=Path, required=True)
    export.add_argument("--output", type=Path, required=True)
    report = commands.add_parser("report", help="Summarize current review decisions and suggested coverage")
    report.add_argument("--review", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    """Run a local-only discovery or reviewed promotion command."""
    args = parse_args()
    try:
        if args.command == "stage":
            stage(args)
        elif args.command == "audit":
            run_inventory_audit(args)
        elif args.command == "promote":
            apply_review(args)
        elif args.command == "export":
            if args.output.exists() or args.output.suffix != ".json":
                raise ValueError("Choose a new JSON export path")
            write_json(args.output, pending_export(read_json(args.review)))
            print(f"Pending proposals written to {args.output}. Inspect URL paths before publishing; no seed changes.")
        else:
            report_review(args.review)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, httpx.HTTPError):
        # Do not log request headers, raw web content or model responses.
        print("Discovery failed. Check source configuration, local model, review format and file paths.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
