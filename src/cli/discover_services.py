"""Discover public-service links using an optional local llama.cpp model."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from src.lib.country_utils import country_code_to_filename
from src.services.service_discovery import (
    LIFE_EVENTS,
    MAX_BATCH,
    PROMPT_VERSION,
    PublicFetcher,
    Source,
    approved_rows,
    cache_key,
    candidates_from_sources,
    classify,
    hostname,
    inspect_candidate,
    review_summary,
    promote,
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
    """Identify previously accepted or rejected hosts to avoid repeated review."""
    excluded = set()
    for path in paths:
        review = read_json(path)
        if review["country"] != country:
            raise ValueError("Exclusion review belongs to a different country")
        excluded.update(row["domain"] for row in review["candidates"]
                        if row.get("review_status") in ("approved", "rejected"))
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
            if suggestion["site_type"] != "unknown":
                cache[key] = suggestion
                write_json(cache_file, cache)
        else:
            suggestion = cache[key]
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
            fetcher = PublicFetcher(web_client, hosts)
            if args.from_review:
                rows = replay_candidates(args.from_review, args.country, args.limit)
            else:
                sources = load_sources(args.registry, args.country, args.jurisdiction, args.life_event)
                excluded = exclude_reviewed(args.exclude_review, args.country)
                source_fetcher = PublicFetcher(web_client, {hostname(source.url) for source in sources})
                rows = candidates_from_sources(
                    sources, source_fetcher, args.max_pages, args.limit, set(known), excluded,
                    {url for urls in known.values() for url in urls},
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
        "summary": review_summary(rows),
    }
    write_json(args.output, review)
    print(f"Staged {len(rows)} candidates in {args.output}; no TOON files changed.")
    print(json.dumps(review["summary"], indent=2))
    if not args.from_review and not any(status == "fetched" for status in source_observations.values()):
        print("No sources fetched successfully; inspect source_observations.")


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
    discover.add_argument("--exclude-review", type=Path, action="append", default=[])
    discover.add_argument("--from-review", type=Path, help="Reclassify the same cohort from an earlier review")
    discover.add_argument("--life-event", choices=LIFE_EVENTS, help="Select curated sources for one life event")
    discover.add_argument("--target-host", action="append", default=[], help="Exact approved target hostname; repeat for more")
    discover.add_argument("--confirm-target-terms", action="store_true", help="Confirm permitted automated/AI use of target hosts")
    discover.add_argument("--output", type=Path, required=True)
    discover.add_argument("--confirm-source-terms", action="store_true")
    review = commands.add_parser("promote", help="Preview or apply one reviewed batch")
    review.add_argument("--review", type=Path, required=True)
    review.add_argument("--apply", action="store_true", help="Write local TOON changes; never push")
    report = commands.add_parser("report", help="Summarize current review decisions and suggested coverage")
    report.add_argument("--review", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    """Run a local-only discovery or reviewed promotion command."""
    args = parse_args()
    try:
        if args.command == "stage":
            stage(args)
        elif args.command == "promote":
            apply_review(args)
        else:
            review = read_json(args.review)
            print(json.dumps(review_summary(review["candidates"]), indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, httpx.HTTPError):
        # Do not log request headers, raw web content or model responses.
        print("Discovery failed. Check source configuration, local model, review format and file paths.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
