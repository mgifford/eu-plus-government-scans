"""Run resumable, time-boxed local inventory audits and service-link discovery."""
from __future__ import annotations

import argparse
import fcntl
import sqlite3
from pathlib import Path
from typing import Any, Callable

import httpx

from src.cli.discover_services import ENDPOINT, LOCAL_DIR, TOON_DIR, api_headers, verify_model
from src.services.inventory_sweep import (
    MAX_SESSION_CANDIDATES,
    Limits,
    SweepStore,
    export_run,
    progress_summary,
    select_country,
    sweep,
)
from src.services.service_discovery import DEFAULT_HTML_KIB, PublicFetcher, classify

DEFAULT_STATE = LOCAL_DIR / "sweep.sqlite3"
REVIEWS = Path("data/discovery/reviews")


def emit(message: str) -> None:
    """Display status immediately, even when output is piped to a log."""
    print(message, flush=True)


def integer_range(low: int, high: int) -> Callable[[str], int]:
    """Build an argparse validator for a bounded integer."""
    def parse(value: str) -> int:
        number = int(value)
        if not low <= number <= high:
            raise argparse.ArgumentTypeError(f"must be between {low} and {high}")
        return number
    return parse


def parse_args() -> argparse.Namespace:
    """Keep the normal workflow to run, status and export."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE,
                        help="Local SQLite checkpoint (choose a new path for a separate sweep)")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Continue the next country or an explicitly selected country")
    run.add_argument("--country", help="Country code; omit to select the next incomplete country")
    run.add_argument("--minutes", type=integer_range(1, 120), default=90)
    run.add_argument("--max-urls", type=integer_range(1, 1000), default=500)
    run.add_argument(
        "--max-candidates", type=integer_range(1, MAX_SESSION_CANDIDATES),
        default=MAX_SESSION_CANDIDATES,
        help="Session suggestion cap; exported packets still contain at most 100 rows",
    )
    run.add_argument("--links-per-page", type=integer_range(1, 5), default=2)
    run.add_argument("--model", choices=("small", "large"), default="small")
    run.add_argument("--model-revision", help="Required for local model suggestions")
    run.add_argument("--audit-only", action="store_true", help="No local model; use a separate state file")
    run.add_argument("--confirm-inventory-terms", action="store_true",
                     help="Confirm automated and, unless audit-only, AI use is permitted for selected seed sources")
    commands.add_parser("status", help="List recent checkpointed sessions")
    export = commands.add_parser("export", help="Recover or publish a session's sanitized review packets")
    export.add_argument("--run", default="latest", help="Session ID or latest")
    export.add_argument("--output-dir", type=Path, required=True)
    export.add_argument("--local-full", action="store_true", help="Full evidence for local review only")
    return parser.parse_args()


def run_session(args: argparse.Namespace, store: SweepStore) -> None:
    """Open bounded local and web clients; never fetch unseeded link destinations."""
    if not args.confirm_inventory_terms:
        raise ValueError("Confirm permitted inventory access and AI-assisted use before running")
    if not args.audit_only and not args.model_revision:
        raise ValueError("Model revision is required unless running audit-only")
    # Audit-only visitation is intentionally separate, to avoid losing the
    # opportunity to mine links in a later model-assisted sweep.
    if args.audit_only and args.state == DEFAULT_STATE:
        raise ValueError("Use a separate --state path before run for audit-only")
    store.check_mode(args.audit_only)
    selected = select_country(TOON_DIR / "countries", REVIEWS, args.country, store)
    if selected is None:
        emit("All country seeds have been attempted in this checkpoint (not necessarily verified).")
        return
    country, seeds, pending, known, decisions = selected
    emit(f"Country: {country}; {len(known)} domains; {len(seeds)} distinct seed URLs; {len(pending)} remaining.")
    emit(f"Time budget {args.minutes} minutes; at most {args.max_urls} URLs and {args.max_candidates} link suggestions.")
    emit("Read-only audit: no redirects followed, no new destination fetched, no seed edits or Git pushes.")
    if not pending:
        emit("No remaining URLs for this country. Omit --country to continue another country.")
        return
    limits = Limits(args.minutes, args.max_urls, args.max_candidates, args.links_per_page)
    model = None if args.audit_only else args.model
    revision = None if args.audit_only else args.model_revision
    with httpx.Client(timeout=60, headers=api_headers() if model else {}, trust_env=False,
                      follow_redirects=False) as local, httpx.Client(
                          timeout=15, trust_env=False, follow_redirects=False) as web:
        if model:
            verify_model(local, model)
        run_id = store.start(country, len(seeds), model, revision)
        emit(f"Session: {run_id} (local checkpoint: {args.state})")
        fetcher = PublicFetcher(web, set(), max_html_kib=DEFAULT_HTML_KIB, max_crawl_delay=30)
        def suggest(row: dict[str, Any]) -> dict[str, Any]:
            return classify(local, ENDPOINT, args.model, row)
        sweep(country, seeds, pending, known, decisions, store, fetcher,
              suggest if model else None, run_id, limits, emit)
    output = LOCAL_DIR / "sweep-runs" / run_id
    paths = export_run(store, run_id, output / "proposals")
    emit(f"{len(paths)} sanitized review packet(s): {output / 'proposals'}")
    emit("Inspect the packets before publishing. Run the same command to continue from the checkpoint.")
    emit("For full original-language evidence, use export --local-full into .local-discovery/.")


def main() -> int:
    """Serialize local runs and expose readable errors without raw request data."""
    args = parse_args()
    if args.command != "run" and not args.state.is_file():
        emit("No checkpoint exists yet. Run a sweep first.")
        return 1
    args.state.parent.mkdir(parents=True, exist_ok=True)
    try:
        with args.state.with_suffix(args.state.suffix + ".lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                emit("Another sweep is using this checkpoint. Stop it or wait for completion.")
                return 1
            store = SweepStore(args.state)
            try:
                if args.command == "run":
                    run_session(args, store)
                elif args.command == "status":
                    rows = progress_summary(TOON_DIR / "countries", REVIEWS, store)
                    total = sum(row[1] for row in rows)
                    remaining = sum(row[2] for row in rows)
                    emit(f"Current seed inventory: {total} distinct country URLs; {remaining} remaining. Attempted or reviewed is not verified.")
                    for country, count, pending in rows:
                        emit(f"  {country}: {pending}/{count} remaining")
                    emit("Recent sessions:")
                    for run_id, country, reason, visits, suggestions in store.recent():
                        emit(f"{run_id} {country}: {visits} URLs, {suggestions} suggestions; {reason or 'unfinished'}")
                else:
                    if args.local_full and not args.output_dir.resolve().is_relative_to(LOCAL_DIR.resolve()):
                        emit("Full evidence must remain inside .local-discovery/. Use sanitized export for GitHub.")
                        return 1
                    paths = export_run(store, args.run, args.output_dir, sanitized=not args.local_full)
                    for path in paths:
                        emit(f"Wrote {path}")
                    emit(f"{len(paths)} packet(s); no seed changes.")
            finally:
                store.close()
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError, AttributeError, httpx.HTTPError):
        emit("Sweep could not complete. Check the selected country, checkpoint, output path, confirmation and local model. Completed URLs are recoverable with export --run latest.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
