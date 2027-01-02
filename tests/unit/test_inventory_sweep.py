"""Offline coverage for the resumable sweep and its restricted network scope."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from src.cli.sweep_inventory import parse_args
from src.services.inventory_sweep import (
    Limits, Reviewed, Seed, SweepStore, audit_row, discover_links, export_run,
    load_seed, pending_seeds, process_seed, select_country, sweep,
)
from src.services.service_discovery import (
    LinkParser, PublicFetcher, Source, metadata_link_kind, pending_export,
    read_json, write_json,
)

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


@pytest.mark.parametrize("limit", [100, 101, 500, 1000])
def test_cli_independent_session_candidate_limit(limit: int) -> None:
    """The CLI accepts sessions larger than the public packet size."""
    with patch("sys.argv", ["sweep_inventory", "run", "--max-candidates", str(limit)]):
        assert parse_args().max_candidates == limit


@pytest.mark.parametrize("limit", [0, 1001])
def test_cli_rejects_out_of_range_session_limit(limit: int) -> None:
    """Session expansion remains explicitly bounded."""
    with patch("sys.argv", ["sweep_inventory", "run", "--max-candidates", str(limit)]):
        with pytest.raises(SystemExit) as error:
            parse_args()
    assert error.value.code == 2


def test_cli_default_candidate_budget() -> None:
    """The default no longer cuts a normal session short at 100 suggestions."""
    with patch("sys.argv", ["sweep_inventory", "run"]):
        args = parse_args()
    assert args.max_candidates == 1000
    assert args.minutes == 90


@pytest.mark.parametrize(("label", "path", "kind"), [
    ("Tilgængelighedserklæring", "/byk-kk-dk", "accessibility_statement"),
    ("Toegankelijkheidsverklaring", "/beleid", "accessibility_statement"),
    ("Accessibility declaration", "/statement", "accessibility_statement"),
    ("Déclaration d’accessibilité", "/declaration", "accessibility_statement"),
    ("Read more", "/tilgaengelighedserklaering.html", "accessibility_statement"),
    ("Privatlivspolitik", "/privatlivspolitik-for-sundhed", "privacy_policy"),
    ("Read more", "/privacy-policy", "privacy_policy"),
    ("Cookiebeleid", "/cookies", "cookie_policy"),
    ("Tilgængelighed", "/tilgaengelighed", None),
    ("Accessible transport", "/accessibility/transport", None),
    ("Apply for disability support", "/disability-benefits", None),
    ("Request access to personal data", "/privacy/rights", None),
    ("Accessibility statement complaints", "/complaints", None),
])
def test_metadata_matching_is_narrow_and_multilingual(
    label: str, path: str, kind: str | None,
) -> None:
    """Distinguish explicit declarations from actual accessibility services."""
    assert metadata_link_kind(label, ROOT.rstrip("/") + path) == kind


@pytest.mark.parametrize("audit_only", [False, True])
def test_statement_and_privacy_links_are_audit_metadata(
    tmp_path: Path, audit_only: bool,
) -> None:
    """Preserve hints without fetching or classifying them, even in audit-only mode."""
    statement = "https://www.was.example.gov/byk-kk-dk"
    privacy = ROOT + "privatlivspolitik-for-sundhed"
    cookie = ROOT + "cookiebeleid"
    service = ROOT + "accessible-transport"
    requests = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        assert str(request.url) == ROOT
        return httpx.Response(200, headers={"content-type": "text/html"}, text=(
            '<html lang="da"><title>Public services</title><footer>'
            f'<a href="{statement}">Tilgængelighedserklæring</a>'
            f'<a href="{statement}">Read more</a>'
            f'<a href="{privacy}">Privatlivspolitik</a>'
            f'<a href="{cookie}">Cookiebeleid</a>'
            '<a href="/privacy-policy?token=private">Privacy policy</a>'
            f'</footer><a href="{service}">Accessible transport</a></html>'
        ))

    store = SweepStore(tmp_path / "state.db")
    seeds = [Seed(ROOT)]
    run = store.start(COUNTRY, 1, None if audit_only else "small", "test")
    classified = []
    logs = []

    def classify(row: dict) -> dict:
        classified.append(row["url"])
        return suggestion(row)

    try:
        with httpx.Client(transport=httpx.MockTransport(respond)) as client, patch(
            "src.services.service_discovery.public_dns", return_value=True
        ), patch("src.services.service_discovery.time.sleep"):
            sweep(
                COUNTRY, seeds, seeds, {"public.example.gov": {ROOT, privacy}},
                no_decisions(), store, PublicFetcher(client, set()),
                None if audit_only else classify, run, Limits(90, 10, 1, 2),
                logs.append,
            )
        assert requests == [ROOT + "robots.txt", ROOT]
        assert classified == ([] if audit_only else [service])
        assert store.seen_candidates(COUNTRY) == (
            set() if audit_only else {service}
        )
        assert any("3 statement/policy link(s)" in log for log in logs)
        assert "  Metadata link observations (not fetched): 3" in logs
        files = export_run(store, run, tmp_path / "public")
        audit = next(read_json(file) for file in files if "-audit-" in file.name)
        metadata = audit["candidates"][0]["metadata_links"]
        assert {m["url"]: m["kind"] for m in metadata} == {
            statement: "accessibility_statement",
            privacy: "privacy_policy",
            cookie: "cookie_policy",
        }
        assert all(m["status"] == "not_fetched" for m in metadata)
        assert all(m["source_language"] == "da" for m in metadata)
        assert "Tilgængelighedserklæring" not in json.dumps(audit, ensure_ascii=False)
        assert "private" not in json.dumps(audit)
        full = export_run(store, run, tmp_path / "local", sanitized=False)
        full_audit = next(read_json(file) for file in full if "-audit-" in file.name)
        assert full_audit["candidates"][0]["metadata_links"][0]["anchor_text"] == (
            "Tilgængelighedserklæring"
        )
    finally:
        store.close()


def test_metadata_export_is_bounded_and_sanitized() -> None:
    """Untrusted metadata cannot deliver arbitrary strings in a public packet."""
    row = audit_row(COUNTRY, ROOT, {"status": "fetched"}, [])
    row["metadata_links"] = [
        {"url": ROOT + "statement", "kind": "accessibility_statement",
         "anchor_text": "private text", "status": "verified",
         "source_language": "da"},
        {"url": ROOT + "policy?token=private", "kind": "privacy_policy"},
        {"url": ROOT + "other", "kind": "malicious kind"},
        {"url": ROOT + "statement", "kind": "accessibility_statement",
         "source_language": "da"},
        {"url": ROOT + "bad", "kind": []},
    ] + [
        {"url": ROOT + f"policy-{i}", "kind": "privacy_policy"}
        for i in range(100)
    ]
    result = pending_export({
        "kind": "inventory_audit", "country": COUNTRY, "candidates": [row],
    })
    links = result["candidates"][0]["metadata_links"]
    assert len(links) == 2  # only the first valid link of each permitted kind
    assert links[0] == {
        "url": ROOT + "statement", "kind": "accessibility_statement",
        "status": "not_fetched", "source_language": "da",
    }
    assert "private" not in json.dumps(result)
    assert "malicious kind" not in json.dumps(result)


def test_large_session_resumes_legacy_checkpoint_and_splits_packets(
    tmp_path: Path,
) -> None:
    """More than 100 new suggestions survive and are exported in 100-row chunks."""
    state = tmp_path / "state.db"
    seeds = [Seed(ROOT + f"seed-{i}") for i in range(208)]
    known = {"public.example.gov": {seed.url for seed in seeds}}
    # A prior session, with an audit row in the old format (no metadata links).
    store = SweepStore(state)
    old_run = store.start(COUNTRY, len(seeds), "small", "test")
    old = audit_row(COUNTRY, seeds[0].url, {"status": "fetched"}, [])
    legacy_link = "https://new.example.gov/legacy-service"
    legacy_proposal = audit_row(
        COUNTRY, legacy_link, {"status": "not_allowlisted"}, [],
    )
    legacy_proposal["source_url"] = seeds[0].url
    store.record(COUNTRY, seeds[0], old_run, "fetched", old, [legacy_proposal])
    store.finish(old_run, "candidate limit")
    store.close()

    def observed(url: str) -> tuple[dict, LinkParser]:
        page = LinkParser()
        page.feed(
            f'<a href="https://new.example.gov/{url.rsplit("/", 1)[-1]}">'
            'Register a birth</a>'
            f'<a href="{legacy_link}">Register a birth</a>'
        )
        return {"status": "fetched"}, page

    store = SweepStore(state)
    try:
        pending = pending_seeds(seeds, COUNTRY, store, no_decisions())
        assert pending == seeds[1:]
        run = store.start(COUNTRY, len(seeds), "small", "test")
        with httpx.Client() as client:
            fetcher = PublicFetcher(client, set())
            with patch.object(fetcher, "observe_once", side_effect=observed) as observe:
                reason = sweep(
                    COUNTRY, seeds, pending, known, no_decisions(), store,
                    fetcher, suggestion, run, Limits(90, 500, 205, 2),
                    lambda _: None,
                )
            assert observe.call_count == 205
        assert reason == "candidate limit"
        assert pending_seeds(seeds, COUNTRY, store, no_decisions()) == seeds[206:]
        paths = export_run(store, run, tmp_path / "public")
        for kind in ("audit", "discovery"):
            packets = [read_json(path) for path in paths if f"-{kind}-" in path.name]
            assert [packet["candidate_count"] for packet in packets] == [100, 100, 5]
        older_paths = export_run(store, old_run, tmp_path / "old")
        assert len(older_paths) == 2
        older = read_json(older_paths[0])
        assert "metadata_links" not in older["candidates"][0]
        assert read_json(older_paths[1])["candidates"][0]["url"] == legacy_link
        assert len(store.completed(COUNTRY)) == 206
        assert len(store.seen_candidates(COUNTRY)) == 206
    finally:
        store.close()


def test_metadata_allowance_is_per_source_host_and_persists_on_resume(
    tmp_path: Path,
) -> None:
    """Repeated policy links never displace services or exceed host/type quotas."""
    seeds = [
        Seed(ROOT, is_root=True),
        Seed(ROOT + "second-page"),
        Seed("https://other.public.example.gov/", is_root=True),
    ]
    known = {
        "public.example.gov": {seed.url for seed in seeds[:2]},
        "other.public.example.gov": {seeds[2].url},
    }
    statement = "https://statements.example.gov/accessibility-statement"
    state = tmp_path / "state.db"
    classified = []

    def observed(url: str) -> tuple[dict, LinkParser]:
        page = LinkParser()
        page.feed(
            f'<a href="{statement}">Tilgængelighedserklæring</a>'
            '<a href="/other-statement">Tilgængelighedserklæring</a>'
            '<a href="/privacy-policy">Privatlivspolitik</a>'
            '<a href="/other-privacy">Privatlivspolitik</a>'
            f'<a href="{url.rstrip("/")}/real-service">Disability services</a>'
        )
        if url == seeds[1].url:
            page.feed('<a href="/cookie-policy">Cookie policy</a>')
        return {"status": "fetched"}, page

    def classify(row: dict) -> dict:
        classified.append(row["url"])
        return suggestion(row)

    store = SweepStore(state)
    first = store.start(COUNTRY, len(seeds), "small", "test")
    with httpx.Client() as client:
        fetcher = PublicFetcher(client, set())
        with patch.object(fetcher, "observe_once", side_effect=observed):
            assert sweep(
                COUNTRY, seeds, seeds, known, no_decisions(), store, fetcher,
                classify, first, Limits(90, 1, 1000, 2), lambda _: None,
            ) == "URL limit"
        store.close()
        store = SweepStore(state)
        try:
            assert store.seen_metadata(COUNTRY) == {
                ("public.example.gov", "accessibility_statement"),
                ("public.example.gov", "privacy_policy"),
            }
            second = store.start(COUNTRY, len(seeds), "small", "test")
            pending = pending_seeds(seeds, COUNTRY, store, no_decisions())
            with patch.object(fetcher, "observe_once", side_effect=observed):
                sweep(
                    COUNTRY, seeds, pending, known, no_decisions(), store,
                    fetcher, classify, second, Limits(90, 10, 1000, 2),
                    lambda _: None,
                )
            first_audit = read_json(export_run(store, first, tmp_path / "a")[0])
            first_links = first_audit["candidates"][0]["metadata_links"]
            assert [link["url"] for link in first_links] == [
                statement, ROOT + "privacy-policy",
            ]
            second_audit = read_json(export_run(store, second, tmp_path / "b")[0])
            assert [
                [link["kind"] for link in row["metadata_links"]]
                for row in second_audit["candidates"]
            ] == [
                ["cookie_policy"],
                ["accessibility_statement", "privacy_policy"],
            ]
            assert len(store.seen_metadata(COUNTRY)) == 5
            assert not store.seen_metadata("DENMARK")
            assert classified == [
                seed.url.rstrip("/") + "/real-service" for seed in seeds
            ]
        finally:
            store.close()
