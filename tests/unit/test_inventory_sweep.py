"""Offline coverage for the resumable sweep and its restricted network scope."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from src.services.inventory_sweep import (
    Limits, Reviewed, Seed, SweepStore, audit_row, discover_links, export_run,
    load_seed, pending_seeds, process_seed, select_country, sweep,
)
from src.services.service_discovery import LinkParser, PublicFetcher, Source, read_json, write_json

COUNTRY = "ICELAND"
ROOT = "https://public.example.gov/"
NEW = "https://new.example.gov/birth"


def seed_file(path: Path, urls: list[str]) -> None:
    """Write minimal synthetic TOON data; never touch actual seeds."""
    write_json(path, {"domains": [{"canonical_domain": "public.example.gov", "subnational": [],
                                  "pages": [{"url": url, "is_root_page": url == ROOT} for url in urls]}]})


def no_decisions() -> Reviewed:
    """Create an empty decision set."""
    return Reviewed(set(), set(), set())


def suggestion(row: dict) -> dict:
    """Return a synthetic model suggestion, not an actual classification."""
    return {"site_type": "public_information", "life_events": ["birth_parenthood"],
            "priority": "important", "evidence": row["anchor_text"], "evidence_language": "is",
            "evidence_en": "Register a birth"}


def test_select_next_country_and_prior_decisions(tmp_path: Path) -> None:
    """Use actual seed filenames, deduplicate URLs and resume after earlier reviews."""
    seeds = tmp_path / "seeds"
    reviews = tmp_path / "reviews"
    seed_file(seeds / "austria.toon", [ROOT])
    seed_file(seeds / "austria_tech.toon", [ROOT + "ignored"])
    seed_file(seeds / "iceland.toon", [ROOT + "old", ROOT, ROOT + "old", ROOT + "new"])
    write_json(reviews / "iceland-reviewed.json", {
        "country": COUNTRY, "host_decisions": [{"domain": "staff.example.gov", "decision": "remove"}],
        "removed_urls": [ROOT + "old"],
        "candidates": [{"url": ROOT, "audit_decision": "retain"},
                       {"url": ROOT + "new", "audit_decision": "retest"}],
    })
    store = SweepStore(tmp_path / "state.db")
    try:
        code, all_seeds, pending, _, _ = select_country(seeds, reviews, None, store)
        assert code == "AUSTRIA"
        run = store.start(code, 1, None, None)
        store.record(code, all_seeds[0], run, "fetched", None, [])
        code, all_seeds, pending, _, decisions = select_country(seeds, reviews, None, store)
        assert code == COUNTRY
        assert len(all_seeds) == 3
        assert all_seeds[0].url == ROOT
        assert [seed.url for seed in pending] == [ROOT + "new"]
        assert decisions.excluded_hosts == {"staff.example.gov"}
    finally:
        store.close()


def test_observe_only_existing_url_no_auth_or_redirect_follow(tmp_path: Path) -> None:
    """Neither a discovered link nor same/cross-host authentication redirect is fetched."""
    requests = []
    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        assert request.url.host == "public.example.gov"
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path == "/go":
            return httpx.Response(302, headers={"Location": "/login?token=private"})
        if request.url.path == "/move":
            return httpx.Response(301, headers={"Location": "https://destination.example.gov/"})
        return httpx.Response(200, headers={"content-type": "text/html"}, text=(
            '<html lang="is"><title>Public services</title><h1>Public services</h1>'
            f'<a href="{NEW}">Register a birth</a><a href="/login">Sign in</a>'
            '<a href="https://staff.example.gov/">Staff site</a></html>'))
    urls = [ROOT, ROOT + "go", ROOT + "move", ROOT + "login", ROOT + "?token=private"]
    path = tmp_path / "iceland.toon"
    seed_file(path, urls)
    _, seeds, known = load_seed(path)
    store = SweepStore(tmp_path / "state.db")
    run = store.start(COUNTRY, len(seeds), "small", "test")
    logs = []
    try:
        with httpx.Client(transport=httpx.MockTransport(respond)) as client, patch(
            "src.services.service_discovery.public_dns", return_value=True
        ), patch("src.services.service_discovery.time.sleep"):
            sweep(COUNTRY, seeds, seeds, known, Reviewed({"staff.example.gov"}, set(), set()), store,
                  PublicFetcher(client, set()), suggestion, run, Limits(90, 100, 100, 2), logs.append)
        assert set(requests) == {ROOT, ROOT + "robots.txt", ROOT + "go", ROOT + "move"}
        assert not any("private" in line for line in logs)
        assert any("Redirect (not followed)" in line for line in logs)
        assert any("birth_parenthood" in line for line in logs)
        assert store.seen_candidates(COUNTRY) == {NEW}
        files = export_run(store, run, tmp_path / "public")
        audit = next(read_json(file) for file in files if "-audit-" in file.name)
        discover = next(read_json(file) for file in files if "-discovery-" in file.name)
        by_url = {row["url"]: row for row in audit["candidates"]}
        assert audit["audit_scope"]["skipped_unsafe_urls"] == 1
        assert audit["audit_scope"]["inspected_urls"] == 3
        assert by_url[ROOT + "login"]["audit_signals"] == ["explicit_authentication_endpoint"]
        assert "authentication_path_redirect" in by_url[ROOT + "go"]["audit_signals"]
        assert by_url[ROOT + "move"]["target"]["redirect_target"] == "https://destination.example.gov/"
        assert discover["candidates"][0]["target"]["status"] == "not_allowlisted"
        assert discover["candidates"][0]["public_access"] == "unknown"
        assert discover["candidates"][0]["source_language"] == "is"
        assert "private" not in json.dumps(audit)
        assert "Register a birth" not in json.dumps(discover)
        assert path.read_text().find("new.example.gov") == -1
    finally:
        store.close()


def test_interruption_resumes_without_reclassifying_completed_links(tmp_path: Path) -> None:
    """A completed URL is durable; the interrupted URL is the next one scheduled."""
    seeds = [Seed(ROOT), Seed(ROOT + "other")]
    known = {"public.example.gov": {seed.url for seed in seeds}}
    page = LinkParser()
    page.feed(f'<a href="{NEW}">Register a birth</a>')
    state = tmp_path / "state.db"
    store = SweepStore(state)
    first = store.start(COUNTRY, 2, "small", "test")
    with httpx.Client() as client:
        fetcher = PublicFetcher(client, set())
        with patch.object(fetcher, "observe_once", side_effect=[({"status": "fetched"}, page), KeyboardInterrupt]):
            reason = sweep(COUNTRY, seeds, seeds, known, no_decisions(), store, fetcher, suggestion, first,
                           Limits(90, 10, 10, 1), lambda _: None)
        assert reason.startswith("interrupted")
        store.close()
        store = SweepStore(state)
        try:
            remaining = pending_seeds(seeds, COUNTRY, store, no_decisions())
            assert remaining == [seeds[1]]
            second = store.start(COUNTRY, 2, "small", "test")
            with patch.object(fetcher, "observe_once", return_value=({"status": "fetched"}, page)):
                with patch(__name__ + ".suggestion", side_effect=AssertionError("duplicate classification")) as classify:
                    sweep(COUNTRY, seeds, remaining, known, no_decisions(), store, fetcher, classify, second,
                          Limits(90, 10, 10, 1), lambda _: None)
            assert not pending_seeds(seeds, COUNTRY, store, no_decisions())
            assert len(export_run(store, first, tmp_path / "first")) == 2
            assert len(export_run(store, second, tmp_path / "second")) == 1
        finally:
            store.close()


def test_export_chunks_and_recovers_unfinished_run(tmp_path: Path) -> None:
    """Packets cap at 100; data survives a run with no finish marker."""
    store = SweepStore(tmp_path / "state.db")
    run = store.start(COUNTRY, 102, None, None)
    try:
        for number in range(102):
            seed = Seed(ROOT + str(number))
            row = audit_row(COUNTRY, seed.url, {"status": "fetched"}, ["public_html_observed"])
            store.record(COUNTRY, seed, run, "fetched", row, [])
        paths = export_run(store, "latest", tmp_path / "exports")
        assert [read_json(path)["candidate_count"] for path in paths] == [100, 2]
        assert all(read_json(path)["country"] == COUNTRY for path in paths)
        with pytest.raises(ValueError):
            export_run(store, run, tmp_path / "exports")
        assert store.run_info(run)[-1] is None
    finally:
        store.close()


def test_delay_and_unsafe_seeds_are_not_fetched(tmp_path: Path) -> None:
    """Do not wait through an excessive robots crawl delay or request a query URL."""
    calls = []
    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, text="User-agent: *\nCrawl-delay: 600\nAllow: /\n")
    with httpx.Client(transport=httpx.MockTransport(respond)) as client, patch(
        "src.services.service_discovery.public_dns", return_value=True
    ), patch("src.services.service_discovery.time.sleep"):
        fetcher = PublicFetcher(client, set(), max_crawl_delay=30)
        store = SweepStore(tmp_path / "state.db")
        try:
            seeds = [Seed(ROOT), Seed(ROOT + "?id=private")]
            run = store.start(COUNTRY, 2, None, None)
            sweep(COUNTRY, seeds, seeds, {"public.example.gov": {seed.url for seed in seeds}}, no_decisions(),
                  store, fetcher, None, run, Limits(90, 100, 100, 2), lambda _: None)
            assert calls == [ROOT + "robots.txt"]
            exported = read_json(export_run(store, run, tmp_path / "out")[0])
            assert exported["candidates"][0]["target"]["status"] == "crawl_delay_exceeds_budget"
            assert exported["audit_scope"]["skipped_unsafe_urls"] == 1
        finally:
            store.close()


def test_no_inference_on_staff_or_login_page() -> None:
    """Do not mine a page bearing strong internal/authentication signals."""
    page = LinkParser()
    page.feed(f'<title>Staff portal</title><input type="password"><a href="{NEW}">Birth service</a>')
    with httpx.Client() as client:
        fetcher = PublicFetcher(client, set())
        with patch.object(fetcher, "observe_once", return_value=(
            {"status": "fetched", "title": "Staff portal", "password_field": True}, page
        )):
            row, proposals, _ = process_seed(COUNTRY, Seed(ROOT), {}, {ROOT}, set(), no_decisions(), fetcher,
                                            suggestion, 3, float("inf"), lambda _: None)
        assert proposals == []
        assert "internal_audience_hint" in row["audit_signals"]
        assert "password_field_observed" in row["audit_signals"]


def test_link_ranking_keeps_other_languages() -> None:
    """Scope exact URLs and rejected hosts without discarding unrelated language labels."""
    page = LinkParser()
    page.feed('<html lang="ja"><a href="https://new.example.gov/service">申請</a>'
              '<a href="https://staff.example.gov/">スタッフ</a>')
    results = discover_links(Source(ROOT, COUNTRY, "unknown"), page, {}, {ROOT}, set(),
                             Reviewed({"staff.example.gov"}, set(), set()), 2)
    assert [row["url"] for row in results] == ["https://new.example.gov/service"]
    assert results[0]["source_language"] == "ja"


def test_max_candidates_and_time_limit_stop_before_next_url(tmp_path: Path) -> None:
    """A session cap stops without falsely checkpointing unattempted pages."""
    seeds = [Seed(ROOT), Seed(ROOT + "other")]
    known = {"public.example.gov": {seed.url for seed in seeds}}
    page = LinkParser()
    page.feed(f'<a href="{NEW}">Register a birth</a>')
    store = SweepStore(tmp_path / "state.db")
    try:
        run = store.start(COUNTRY, 2, "small", "test")
        with httpx.Client() as client:
            fetcher = PublicFetcher(client, set())
            with patch.object(fetcher, "observe_once", return_value=({"status": "fetched"}, page)) as observe:
                reason = sweep(COUNTRY, seeds, seeds, known, no_decisions(), store, fetcher, suggestion, run,
                               Limits(90, 100, 1, 2), lambda _: None)
                assert reason == "candidate limit"
                assert observe.call_count == 1
            remaining = pending_seeds(seeds, COUNTRY, store, no_decisions())
            run = store.start(COUNTRY, 2, "small", "test")
            with patch("src.services.inventory_sweep.time.monotonic", side_effect=[0, 61, 61]), patch.object(
                fetcher, "observe_once", side_effect=AssertionError("deadline exceeded")
            ):
                reason = sweep(COUNTRY, seeds, remaining, known, no_decisions(), store, fetcher, suggestion, run,
                               Limits(1, 100, 1, 2), lambda _: None)
            assert reason == "time limit"
            assert pending_seeds(seeds, COUNTRY, store, no_decisions()) == [seeds[1]]
        with pytest.raises(ValueError):
            store.check_mode(True)
    finally:
        store.close()
