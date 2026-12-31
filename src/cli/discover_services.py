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
    MAX_BATCH,
    PROMPT_VERSION,
    PublicFetcher,
    Source,
    approved_rows,
    cache_key,
    candidates_from_sources,
    classify,
    hostname,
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


def load_sources(path: Path, country: str, jurisdiction: str | None) -> list[Source]:
    """Select explicitly curated source URLs for one country."""
    sources = []
    for row in read_json(path)["sources"]:
        if row["country"] != country or (jurisdiction and row["jurisdiction"] != jurisdiction):
            continue
        url = row["url"]
        if safe_url(url) != url:
            raise ValueError(f"Unsafe or noncanonical source URL: {url}")
        sources.append(Source(url, country, row["jurisdiction"], tuple(row.get("subnational", []))))
    if not sources:
        raise ValueError("No matching curated sources; extend the registry explicitly")
    return sources


def existing_hosts(country: str) -> set[str]:
    """Read the selected country seed file without altering it."""
    stem = country_code_to_filename(country)
    seed = read_json(TOON_DIR / "countries" / f"{stem}.toon")
    return {entry["canonical_domain"].lower() for entry in seed["domains"]}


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


def stage(args: argparse.Namespace) -> None:
    """Collect and classify links; write a local review file, not TOON seeds."""
    if not args.confirm_source_terms:
        raise ValueError("Review source terms for automated and AI-assisted use, then pass --confirm-source-terms")
    if args.output.exists():
        raise ValueError("Review file exists; choose a different --output to preserve it")
    sources = load_sources(args.registry, args.country, args.jurisdiction)
    known = existing_hosts(args.country)
    excluded = exclude_reviewed(args.exclude_review, args.country)
    cache_file = LOCAL_DIR / "classification-cache.json"
    cache: dict[str, Any] = read_json(cache_file) if cache_file.exists() else {}
    with httpx.Client(timeout=60, headers=api_headers(), trust_env=False, follow_redirects=False) as model_client:
        verify_model(model_client, args.model)
        with httpx.Client(timeout=15, trust_env=False, follow_redirects=False) as web_client:
            fetcher = PublicFetcher(web_client, {hostname(source.url) for source in sources})
            rows = candidates_from_sources(sources, fetcher, args.max_pages, args.limit, known, excluded)
        for row in rows:
            key = cache_key(f"{args.model}:{args.model_revision}", row)
            if key not in cache:
                suggestion = classify(model_client, ENDPOINT, args.model, row)
                if suggestion["site_type"] != "unknown":
                    cache[key] = suggestion
                    write_json(cache_file, cache)
            else:
                suggestion = cache[key]
            row.update(suggestion)
            row.update(review_status="pending", verified_public_url=False, review_note="")
    review = {
        "schema_version": 1, "country": args.country, "jurisdiction": args.jurisdiction,
        "created_at": datetime.now(timezone.utc).isoformat(), "model": args.model,
        "model_revision": args.model_revision, "prompt_version": PROMPT_VERSION,
        "candidates": rows, "source_observations": fetcher.observations,
    }
    write_json(args.output, review)
    print(f"Staged {len(rows)} candidates in {args.output}; no TOON files changed.")
    if not any(status == "fetched" for status in fetcher.observations.values()):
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
            "schema_version": 1, "country": country, "model": review.get("model"),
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
    discover.add_argument("--output", type=Path, required=True)
    discover.add_argument("--confirm-source-terms", action="store_true")
    review = commands.add_parser("promote", help="Preview or apply one reviewed batch")
    review.add_argument("--review", type=Path, required=True)
    review.add_argument("--apply", action="store_true", help="Write local TOON changes; never push")
    return parser.parse_args()


def main() -> int:
    """Run a local-only discovery or reviewed promotion command."""
    args = parse_args()
    try:
        if args.command == "stage":
            stage(args)
        else:
            apply_review(args)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, httpx.HTTPError):
        # Do not log request headers, raw web content or model responses.
        print("Discovery failed. Check source configuration, local model, review format and file paths.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
