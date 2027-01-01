"""Offline regression tests for local discovery and reviewed seed promotion."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import httpx

from src.cli.discover_services import (
    exclude_reviewed, load_sources, parse_args, replay_candidates, report_review, stage, run_inventory_audit,
)
from src.services.service_discovery import (
    LinkParser,
    approved_rows,
    audit_inventory,
    pending_export,
    PublicFetcher,
    Source,
    candidates_from_sources,
    classify,
    inspect_candidate,
    inventory_review_coverage,
    review_summary,
    promote,
    review_suggestion,
    safe_url,
    write_json,
)


def candidate(domain: str = "services.example.gov", country: str = "ICELAND") -> dict:
    """Return a synthetic human-reviewed candidate."""
    return {
        "domain": domain,
        "url": f"https://{domain}/birth",
        "country": country,
        "jurisdiction": "IS",
        "subnational": [],
        "source_url": "https://official.example.gov/services",
        "source_title": "Citizen services",
        "anchor_text": "Register a birth",
        "site_type": "public_transaction",
        "life_events": ["birth_parenthood"],
        "evidence": "Register a birth",
        "review_status": "approved",
        "verified_public_url": True,
        "review_note": "Verified official source and public registration entry point.",
    }


class PromotionTests(unittest.TestCase):
    """Ensure local promotion is bounded, additive and country-specific."""

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.seed = self.root / "countries" / "iceland.toon"
        self.index = self.root / "index.json"
        write_json(self.seed, {
            "version": "0.1-seed", "country": "Iceland", "domain_count": 1,
            "page_count": 1,
            "domains": [{
                "canonical_domain": "services.example.gov", "subnational": [],
                "pages": [{"url": "https://services.example.gov/", "is_root_page": True,
                           "accessibility_score": "0.9"}],
            }],
        }, compact_colon=True)
        write_json(self.index, {"countries": [
            {"country": "Iceland", "file": "data/toon-seeds/countries/iceland.toon",
             "domain_count": 1, "page_count": 1},
            {"country": "Canada", "file": "data/toon-seeds/countries/canada.toon",
             "domain_count": 7, "page_count": 8},
        ]})

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_preview_then_apply_is_additive_and_idempotent(self) -> None:
        """Preserve historical scores and append pages and new domains."""
        before = self.seed.read_bytes()
        index_before = self.index.read_bytes()
        row = candidate("regional.example.com")
        row["subnational"] = [{"code": "IS-1", "name": "Example region"}]
        review = {"country": "ICELAND", "candidates": [candidate(), row]}
        self.assertEqual(promote(review, "ICELAND", self.root), {"new_domains": 1, "new_pages": 2})
        self.assertEqual(self.seed.read_bytes(), before)
        self.assertEqual(self.index.read_bytes(), index_before)
        self.assertEqual(promote(review, "ICELAND", self.root, apply=True), {"new_domains": 1, "new_pages": 2})
        result = json.loads(self.seed.read_text())
        self.assertEqual((result["domain_count"], result["page_count"]), (2, 3))
        self.assertEqual(result["domains"][0]["pages"][0]["accessibility_score"], "0.9")
        self.assertEqual(result["domains"][1]["subnational"], row["subnational"])
        self.assertFalse(result["domains"][1]["pages"][0]["is_root_page"])
        self.assertEqual(json.loads(self.index.read_text())["countries"][1], json.loads(index_before)["countries"][1])
        self.assertEqual(promote(review, "ICELAND", self.root, apply=True), {"new_domains": 0, "new_pages": 0})

    def test_unapproved_and_login_only_rows(self) -> None:
        """Pending candidates do not promote; approved login-only rows fail closed."""
        row = candidate()
        row["review_status"] = "pending"
        review = {"country": "ICELAND", "candidates": [row]}
        self.assertEqual(promote(review, "ICELAND", self.root, apply=True)["new_pages"], 0)
        row.update(review_status="approved", site_type="public_authentication")
        with self.assertRaises(ValueError):
            promote(review, "ICELAND", self.root, apply=True)

    def test_invalid_or_oversized_batch_does_not_change_seed(self) -> None:
        """Reject wrong-country, duplicate and oversized batches."""
        before = self.seed.read_bytes()
        for rows in ([candidate(country="CANADA")], [candidate(), candidate()],
                     [candidate(f"service-{i}.example.com") for i in range(101)]):
            with self.assertRaises(ValueError):
                promote({"country": "ICELAND", "candidates": rows}, "ICELAND", self.root, apply=True)
        self.assertEqual(self.seed.read_bytes(), before)


    def test_v2_requires_operator_access_and_allows_distinct_pages(self) -> None:
        """Publish several useful service paths, but never a bare login or unknown operator."""
        row = candidate()
        row.update(operator="government", public_access="partly_authenticated", priority="essential")
        other = dict(row, url="https://services.example.gov/pension")
        review = {"schema_version": 2, "country": "ICELAND", "candidates": [row, other]}
        self.assertEqual(promote(review, "ICELAND", self.root), {"new_domains": 0, "new_pages": 2})
        for field, value in (("operator", "unknown"), ("operator", "commercial"), ("public_access", "login_only")):
            bad = dict(row, **{field: value})
            with self.assertRaises(ValueError):
                promote(dict(review, candidates=[bad]), "ICELAND", self.root)


    def test_service_kind_promotion(self) -> None:
        """Keep legacy reviews compatible, but reject explicit directory and sign-in kinds."""
        row = dict(candidate(), operator="government", public_access="public",
                   priority="essential", service_kind="eligibility_checker")
        review = {"schema_version": 2, "country": "ICELAND", "candidates": [row]}
        self.assertEqual(promote(review, "ICELAND", self.root)["new_pages"], 1)
        for kind in ("authentication", "directory", "invented"):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                promote(dict(review, candidates=[dict(row, service_kind=kind)]), "ICELAND", self.root)



class DiscoveryTests(unittest.TestCase):
    """Check public URL filtering, source bounds and local inference."""

    def test_safe_urls(self) -> None:
        """Reject non-HTTPS, userinfo, nonstandard ports, credentials and queries."""
        self.assertEqual(safe_url("/birth#section", "https://example.gov/"), "https://example.gov/birth")
        for url in ("http://example.gov/", "https://user:pass@example.gov/",
                    "https://example.gov:8080/", "https://127.0.0.1/", "https://example.gov/?token=secret"):
            self.assertIsNone(safe_url(url))

    def test_source_discovery_stays_on_curated_host(self) -> None:
        """Stage a non-government-suffix link but never fetch it automatically."""
        request_hosts: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            request_hosts.append(request.url.host)
            if request.url.path == "/robots.txt":
                return httpx.Response(200, text="User-agent: *\nAllow: /\n")
            return httpx.Response(
                200, headers={"content-type": "text/html"},
                text='<title>Birth services</title><a href="https://registry.example.com/birth">Register birth</a>'
                     '<a href="/more">More services</a>',
            )

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with patch("src.services.service_discovery.public_dns", return_value=True), patch("src.services.service_discovery.time.sleep"):
                results = candidates_from_sources(
                    [Source("https://official.example.gov/", "ICELAND", "IS")],
                    PublicFetcher(client, {"official.example.gov"}), 2, 1, set(),
                )
        self.assertEqual(results[0]["domain"], "registry.example.com")
        self.assertEqual(request_hosts, ["official.example.gov"] * 3)

    def test_deceptive_urls_do_not_reach_dns_or_transport(self) -> None:
        """Reject URLs that mention an allowed host without matching it."""
        allowed = "official.example.gov"
        deceptive_urls = (
            f"https://{allowed}.example.com/",
            f"https://not-{allowed}/",
            f"https://sub.{allowed}/",
            f"https://other.example.com/{allowed}",
            f"https://{allowed}@other.example.com/",
            f"https://other.example.com@{allowed}/",
        )

        def handler(request: httpx.Request) -> httpx.Response:
            self.fail(f"Unexpected request to {request.url.host}")

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with patch("src.services.service_discovery.public_dns") as dns:
                fetcher = PublicFetcher(client, {allowed})
                for url in deceptive_urls:
                    with self.subTest(url=url):
                        self.assertIsNone(fetcher.get(url))
                        self.assertEqual(fetcher.observations[url], "host_not_allowed")
                dns.assert_not_called()

    def test_deceptive_redirect_hostname_is_not_followed(self) -> None:
        """Do not resolve or contact an unapproved redirect lookalike."""
        allowed = "official.example.gov"
        original = f"https://{allowed}/pension"
        redirect_targets = (
            f"https://{allowed}.example.com/pension",
            f"https://other.example.com/{allowed}",
        )
        for target in redirect_targets:
            with self.subTest(target=target):
                request_hosts: list[str] = []

                def handler(request: httpx.Request) -> httpx.Response:
                    request_hosts.append(request.url.host)
                    self.assertEqual(request.url.host, allowed)
                    if request.url.path == "/robots.txt":
                        return httpx.Response(404)
                    return httpx.Response(302, headers={"Location": target})

                with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                    with patch(
                        "src.services.service_discovery.public_dns", return_value=True
                    ) as dns, patch("src.services.service_discovery.time.sleep"):
                        result = PublicFetcher(client, {allowed}).inspect(original)
                self.assertEqual(result["status"], "redirect_host_not_allowed")
                self.assertEqual(result["redirect_target"], target)
                self.assertEqual(result["redirect_chain"], [original])
                self.assertEqual(request_hosts, [allowed, allowed])
                self.assertEqual([call.args for call in dns.call_args_list],
                                 [(allowed,), (allowed,)])

    def test_robots_denial(self) -> None:
        """Do not fetch a source disallowed by robots.txt."""
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.path, "/robots.txt")
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with patch("src.services.service_discovery.public_dns", return_value=True):
                fetcher = PublicFetcher(client, {"official.example.gov"})
                self.assertIsNone(fetcher.get("https://official.example.gov/"))

    def test_model_output_requires_exact_evidence(self) -> None:
        """Reject invented evidence and unknown taxonomy codes."""
        row = candidate()
        self.assertEqual(review_suggestion('{"site_type":"public_information","life_events":["health"],"evidence":"invented"}', row)["site_type"], "unknown")
        self.assertEqual(review_suggestion('{"site_type":"public_transaction","life_events":["birth_parenthood"],"evidence":"Register a birth"}', row)["site_type"], "public_transaction")

    def test_classify_local_request(self) -> None:
        """Send structured, bounded evidence to the local endpoint."""
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(str(request.url), "http://127.0.0.1:8080/v1/chat/completions")
            payload = json.loads(request.content)
            self.assertEqual(payload["model"], "small")
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({
                "site_type": "public_transaction", "life_events": ["birth_parenthood"],
                "evidence": "Register a birth",
            })}}]})

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            result = classify(client, "http://127.0.0.1:8080/v1", "small", candidate())
        self.assertEqual(result["life_events"], ["birth_parenthood"])

    def test_declared_language_and_alternates_are_observations(self) -> None:
        """Observe declared alternatives without fetching or claiming site-wide availability."""
        host = "official.example.gov"
        root = f"https://{host}/"
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.host, host)
            if request.url.path == "/robots.txt":
                return httpx.Response(404)
            return httpx.Response(200, headers={"content-type": "text/html"}, text=(
                '<html lang="IS"><head><title>Þjónusta</title>'
                '<link rel="alternate" hreflang="en-GB" href="/en/service">'
                '<link rel="alternate" hreflang="pl" href="https://other.example.gov/pl">'
                '<link rel="alternate" hreflang="x-default" href="/default">'
                '<link rel="alternate" hreflang="fr" href="/fr?token=private">'
                '<link rel="alternate" hreflang="bad language" href="/bad">'
                '<link rel="alternate" hreflang="fr" href="https://translate.google.com/"></head>'
                '<body><a href="/birth">Skrá fæðingu</a>'
                '<a href="https://translate.google.com/">Translate</a></body></html>'
            ))
        with httpx.Client(transport=httpx.MockTransport(handler)) as client, patch(
            "src.services.service_discovery.public_dns", return_value=True
        ), patch("src.services.service_discovery.time.sleep"):
            fetcher = PublicFetcher(client, {host})
            rows = candidates_from_sources([Source(root, "ICELAND", "IS")], fetcher, 1, 5, set())
            inspect_candidate(rows[0], fetcher, {})
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["source_language"], "is")
        self.assertEqual(row["source_machine_translation_signals"], ["google_translate_link"])
        expected = [{"language": "en-gb", "url": root + "en/service"},
                    {"language": "pl", "url": "https://other.example.gov/pl"}]
        self.assertEqual(row["source_language_alternates"], expected)
        self.assertEqual(row["target"]["language"], "is")
        self.assertEqual(row["target"]["language_alternates"], expected)

    def test_machine_translation_controls_do_not_imply_language_versions(self) -> None:
        """Observe known widget/link signals, never treat them as alternate publications."""
        parser = LinkParser()
        parser.feed(
            '<html lang="is"><script src="//translate.google.com/translate_a/element.js"></script>'
            '<script src="https://cdn.weglot.com/weglot.min.js"></script>'
            '<a href="https://translate.google.com/?sl=is&amp;tl=en">Translate</a>'
            '<script>fake <a href="https://translate.google.com">ignore</a></script>'
            '<a href="https://translate.google.com.example.org/">Lookalike</a>'
            '<div id="google_translate_element"></div></html>'
        )
        self.assertEqual(parser.translation_signals, {
            "google_translate_link", "google_translate_widget", "third_party_translation_widget",
        })
        self.assertEqual(parser.language, "is")
        self.assertEqual(parser.alternates("https://official.example.gov/"), [])
        other = LinkParser()
        other.feed('<a href="https://translate.google.com.example.org/">Lookalike</a>')
        self.assertEqual(other.translation_signals, set())

    def test_translation_keeps_literal_evidence_and_requires_review(self) -> None:
        """A model suggestion is not official English or a reviewed translation."""
        row = dict(candidate(), anchor_text="Skrá fæðingu", source_language="is",
                   operator="government", public_access="public", priority="essential")
        suggestion = review_suggestion(json.dumps({
            "site_type": "public_transaction", "life_events": ["birth_parenthood"],
            "operator": "government", "public_access": "public", "priority": "essential",
            "evidence": "Skrá fæðingu", "evidence_language": "is", "evidence_en": "Register a birth",
        }), row)
        row.update(suggestion)
        self.assertEqual(row["translation_status"], "pending")
        review = {"schema_version": 2, "country": "ICELAND", "candidates": [row]}
        self.assertEqual(approved_rows(review, "ICELAND")[0]["evidence_en"], "")
        row["translation_status"] = "reviewed"
        row["language_versions"] = [{
            "language": "en", "url": "https://services.example.gov/en/",
            "scope": "site", "status": "advertised", "publication_type": "unknown",
            "review_note": "English site link only.",
        }]
        row["official_english"] = {
            "url": "https://services.example.gov/en/birth",
            "evidence": "Register your newborn", "review_note": "Verified parallel official page.",
        }
        published = approved_rows(review, "ICELAND")[0]
        self.assertEqual(published["evidence"], "Skrá fæðingu")
        self.assertEqual(published["evidence_en"], "Register a birth")
        self.assertEqual(published["official_english"]["evidence"], "Register your newborn")
        self.assertEqual(published["translation_origin"], "model_translation")
        self.assertEqual(published["language_versions"][0]["scope"], "site")
        self.assertEqual(published["language_versions"][0]["publication_type"], "unknown")
        row["translation_origin"] = "source_english"
        with self.assertRaises(ValueError):
            approved_rows(review, "ICELAND")

    def test_pending_export_omits_raw_text_and_resets_approval(self) -> None:
        """Pending exports preserve provenance and options, never page text or approval."""
        row = dict(candidate(), source_title="Private name", anchor_text="Private name",
                   review_note="Private note", evidence="Private name", evidence_en="Private name",
                   source_language="is", evidence_language="is",
                   source_machine_translation_signals=["google_translate_link", "Private name"],
                   target={"status": "redirect_host_not_allowed", "title": "Private name",
                           "headings": "Private name", "redirect_target": "https://other.example.gov/",
                           "redirect_chain": ["https://services.example.gov/birth"]})
        review = {"country": "ICELAND", "candidates": [row],
                  "source_observations": {"https://official.example.gov/": "fetched"}}
        exported = pending_export(review)
        self.assertNotIn("Private", json.dumps(exported))
        self.assertEqual(exported["source_observations"], review["source_observations"])
        result = exported["candidates"][0]
        self.assertEqual(result["review_status"], "pending")
        self.assertEqual(result["evidence_language_suggestion"], "is")
        self.assertEqual(result["source_machine_translation_signals"], ["google_translate_link"])
        self.assertEqual(result["target"]["redirect_target"], "https://other.example.gov/")
        self.assertNotIn("verified_public_url", result)
        self.assertEqual(approved_rows(exported, "ICELAND"), [])
        with self.assertRaises(ValueError):
            pending_export(dict(review, candidates=[dict(row, url="https://example.gov/?token=private")]))
        with self.assertRaises(ValueError):
            pending_export(dict(review, candidates=[row] * 101))

    def test_parser_ignores_scripts(self) -> None:
        """Do not treat script content as links."""
        parser = LinkParser()
        parser.feed('<title>Public services</title><script>fake</script><a href="/birth">Birth service</a>')
        self.assertEqual(parser.links, [("/birth", "Birth service")])
        self.assertEqual(parser.title, "Public services")


    def test_inventory_audit_redirect_and_login_signals(self) -> None:
        """Observe approved redirects, auth hints, and errors without inferring removals."""
        host = "legacy.example.gov"
        root = f"https://{host}"
        target_host = "services.example.gov"
        final = f"https://{target_host}/public"
        requests = []
        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(str(request.url))
            self.assertIn(request.url.host, {host, target_host})
            if request.url.path == "/robots.txt":
                return httpx.Response(404)
            if request.url.path == "/alias":
                return httpx.Response(301, headers={"Location": final})
            if request.url.path == "/external-login":
                return httpx.Response(302, headers={"Location": "https://login.microsoftonline.com/authorize?state=opaque"})
            if request.url.path == "/local-login":
                return httpx.Response(302, headers={"Location": "/login.aspx?ReturnUrl=/private"})
            if request.url.path == "/blocked":
                return httpx.Response(403)
            if request.url.path == "/parked":
                return httpx.Response(200, headers={"content-type": "text/html"}, text="<title>Domain for sale</title>")
            if request.url.path == "/staff":
                return httpx.Response(200, headers={"content-type": "text/html"}, text="<title>Starfsmannavefur</title>")
            if request.url.path == "/password":
                return httpx.Response(200, headers={"content-type": "text/html"},
                                      text='<title>Sign in</title><input type="password">')
            return httpx.Response(200, headers={"content-type": "text/html"},
                                  text='<title>Public services</title><a href="/login">Sign in</a>')
        known = {host: {root + p for p in ("/alias", "/external-login", "/local-login", "/blocked",
                                          "/parked", "/password", "/staff", "/query?id=opaque")},
                 target_host: {final}, "not-selected.example.gov": {"https://not-selected.example.gov/"}}
        with httpx.Client(transport=httpx.MockTransport(handler)) as client, patch(
            "src.services.service_discovery.public_dns", return_value=True
        ), patch("src.services.service_discovery.time.sleep"):
            audit = audit_inventory("ICELAND", known, PublicFetcher(client, {host, target_host}), 100)
        rows = {r["url"]: r for r in audit["candidates"]}
        self.assertEqual(audit["audit_scope"]["inventory_urls"], 10)
        self.assertEqual(audit["audit_scope"]["matched_urls"], 9)
        self.assertEqual(audit["audit_scope"]["skipped_unsafe_urls"], 1)
        self.assertEqual(audit["audit_scope"]["inspected_urls"], 8)
        self.assertEqual(rows[root+"/alias"]["target"]["redirect_codes"], [301])
        self.assertIn("redirect_to_known_url", rows[root+"/alias"]["audit_signals"])
        self.assertIn("authentication_provider_redirect", rows[root+"/external-login"]["audit_signals"])
        self.assertEqual(rows[root+"/external-login"]["target"]["redirect_host_hint"], "login.microsoftonline.com")
        self.assertIn("authentication_path_redirect", rows[root+"/local-login"]["audit_signals"])
        self.assertIn("password_field_observed", rows[root+"/password"]["audit_signals"])
        self.assertIn("possible_parked_page", rows[root+"/parked"]["audit_signals"])
        self.assertIn("internal_audience_hint", rows[root+"/staff"]["audit_signals"])
        self.assertEqual(rows[final]["audit_signals"], ["public_html_observed"])
        self.assertEqual(rows[root+"/blocked"]["audit_signals"], ["unavailable_or_blocked"])
        self.assertFalse(any("opaque" in url or "microsoftonline" in url for url in requests))
        exported = pending_export(audit)
        self.assertEqual(exported["kind"], "pending_inventory_audit")
        self.assertNotIn("opaque", json.dumps(exported))
        self.assertNotIn("ReturnUrl", json.dumps(exported))
        self.assertNotIn("Domain for sale", json.dumps(exported))
        self.assertEqual(exported["audit_scope"], audit["audit_scope"])
        self.assertEqual(exported["audit_summary"], audit["audit_summary"])
        with self.assertRaises(ValueError):
            approved_rows(exported, "ICELAND")

    def test_inventory_audit_requires_scope_and_respects_slice(self) -> None:
        """Select only exact existing hosts and cap work without scanning all inventory."""
        known = {"example.gov": {"https://example.gov/a", "https://example.gov/b"},
                 "other.example.gov": {"https://other.example.gov/a"}}
        with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404))) as client:
            fetcher = PublicFetcher(client, {"example.gov"})
            with patch.object(fetcher, "inspect", return_value={"status": "fetched"}) as inspect:
                audit = audit_inventory("ICELAND", known, fetcher, 1, 0)
                inspect.assert_called_once_with("https://example.gov/a")
            self.assertEqual(audit["audit_scope"]["next_offset"], 1)
            with self.assertRaises(ValueError):
                audit_inventory("ICELAND", known, fetcher, 101)
            with self.assertRaises(ValueError):
                audit_inventory("ICELAND", known, fetcher, 1, -1)

    def test_audit_cli_needs_explicit_confirmation(self) -> None:
        """Do not perform an audit until exact target terms are confirmed."""
        with tempfile.TemporaryDirectory() as directory:
            with patch("sys.argv", ["discover_services", "audit", "--country", "ICELAND",
                                    "--target-host", "example.gov", "--output", str(Path(directory)/"audit.json")]):
                args = parse_args()
            with patch("src.cli.discover_services.httpx.Client") as client, self.assertRaises(ValueError):
                run_inventory_audit(args)
            client.assert_not_called()

    def test_target_redirect_to_existing_domain(self) -> None:
        """Resolve an approved alias to an existing authority, not a new domain."""
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/robots.txt":
                return httpx.Response(200, text="User-agent: *\nAllow: /\n")
            if request.url.host == "old.example.gov":
                return httpx.Response(301, headers={"Location": "https://new.example.gov/pension"})
            return httpx.Response(200, headers={"content-type": "text/html"},
                                  text="<title>Pensions</title><h1>Apply for retirement pension</h1>")

        row = candidate("old.example.gov")
        known = {"new.example.gov": {"https://new.example.gov/"}}
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with patch("src.services.service_discovery.public_dns", return_value=True), patch("src.services.service_discovery.time.sleep"):
                fetcher = PublicFetcher(client, {"old.example.gov", "new.example.gov"})
                inspect_candidate(row, fetcher, known)
        self.assertEqual(row["linked_url"], "https://old.example.gov/birth")
        self.assertEqual(row["domain"], "new.example.gov")
        self.assertEqual(row["inventory_match"], "new_service_path")
        self.assertEqual(row["target"]["headings"], "Apply for retirement pension")
        self.assertEqual(row["target"]["redirect_chain"], [row["linked_url"], row["url"]])

    def test_target_redirect_unapproved_host_never_fetched(self) -> None:
        """Record safe redirect evidence, but do not follow a non-allowlisted host."""
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.host, "old.example.gov")
            if request.url.path == "/robots.txt":
                return httpx.Response(404)
            return httpx.Response(302, headers={"Location": "https://new.example.gov/"})

        row = candidate("old.example.gov")
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with patch("src.services.service_discovery.public_dns", return_value=True), patch("src.services.service_discovery.time.sleep"):
                fetcher = PublicFetcher(client, {"old.example.gov"})
                inspect_candidate(row, fetcher, {"new.example.gov": {"https://new.example.gov/"}})
                other = candidate("unlisted.example.gov")
                inspect_candidate(other, fetcher, {})
        self.assertEqual(row["target"]["status"], "redirect_host_not_allowed")
        self.assertEqual(row["redirect_inventory_match"], "known_url")
        self.assertEqual(row["domain"], "old.example.gov")
        self.assertEqual(other["target"]["status"], "not_allowlisted")

    def test_v2_evidence_and_summary(self) -> None:
        """Do not accept generic source titles or conflate suggestions and approvals."""
        row = candidate()
        row["target"] = {"status": "fetched", "title": "Benefits", "headings": "Apply for retirement pension"}
        proposal = {"site_type": "public_transaction", "life_events": ["retirement"],
                    "operator": "government", "public_access": "partly_authenticated", "priority": "essential"}
        self.assertEqual(review_suggestion(json.dumps(dict(proposal, evidence="Citizen services")), row)["site_type"], "unknown")
        row.update(review_suggestion(json.dumps(dict(proposal, evidence="Apply for retirement pension")), row))
        row["review_status"] = "pending"
        result = review_summary([row])
        self.assertEqual(result["life_events"]["retirement"], 1)
        self.assertEqual(result["life_events"]["immigration"], 0)
        self.assertEqual(result["manual_acceptance"], {"approved": 0, "decided": 0, "total": 1})
        self.assertEqual(result["approved_life_events"], {})

    def test_replay_discards_old_classification(self) -> None:
        """Re-evaluate the exact original link without inheriting approval."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review.json"
            row = candidate()
            row["linked_url"] = "https://old.example.gov/birth"
            write_json(path, {"country": "ICELAND", "candidates": [row]})
            rows = replay_candidates(path, "ICELAND", 25)
            self.assertEqual(rows[0]["url"], row["linked_url"])
            self.assertNotIn("review_status", rows[0])
            self.assertNotIn("site_type", rows[0])
            with self.assertRaises(ValueError):
                replay_candidates(path, "CANADA", 25)

    def test_life_event_source_filter(self) -> None:
        """Select targeted curated sources, not an unrestricted web search."""
        registry = Path("data/discovery/service_sources.json")
        sources = load_sources(registry, "ICELAND", None, "retirement")
        self.assertTrue(sources)
        self.assertTrue(all("pensions" in source.url for source in sources))


    def test_central_portal_path_quota(self) -> None:
        """A centralized existing host yields more than three useful paths, within bounds."""
        host = "portal.example.gov"
        root = f"https://{host}/"
        entries = "".join(f'<a href="/service-{i}">Apply for housing service {i}</a>'
                          for i in range(24))

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/robots.txt":
                return httpx.Response(404)
            return httpx.Response(200, text=entries, headers={"content-type": "text/html"})

        with httpx.Client(transport=httpx.MockTransport(handler)) as client, patch(
            "src.services.service_discovery.public_dns", return_value=True
        ), patch("src.services.service_discovery.time.sleep"):
            fetcher = PublicFetcher(client, {host})
            rows = candidates_from_sources(
                [Source(root, "ICELAND", "IS")], fetcher, 1, 25, {host},
                existing_urls={root, root + "service-0"}, paths_per_host=18,
            )
            self.assertEqual(len(rows), 18)
            self.assertNotIn(root + "service-0", {row["url"] for row in rows})
            self.assertEqual(len(candidates_from_sources(
                [Source(root, "ICELAND", "IS")], fetcher, 1, 5, {host},
                paths_per_host=18,
            )), 5)
            self.assertEqual(len(candidates_from_sources(
                [Source(root, "ICELAND", "IS")], fetcher, 1, 25, set(),
                paths_per_host=4,
            )), 4)
            with self.assertRaises(ValueError):
                candidates_from_sources([Source(root, "ICELAND", "IS")],
                                        fetcher, 1, 25, {host}, paths_per_host=101)

    def test_topic_and_navigation_prioritization(self) -> None:
        """Immigration-specific links outrank unrelated global navigation and direct crawl."""
        host = "portal.example.gov"
        root = f"https://{host}/immigration"
        requests = []
        main = (
            '<nav><a href="/health">Long description of health services</a>'
            '<a href="/visa">Visa</a></nav>'
            '<main><a href="/residence-permit">Residence permit</a>'
            '<a href="/dvalarleyfi">Dvalarleyfi</a>'
            '<a href="/other">Umsókn</a>'
            '<a href="/login">Sign in</a></main>'
        )

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request.url.path)
            if request.url.path == "/robots.txt":
                return httpx.Response(404)
            return httpx.Response(200, text=main if request.url.path == "/immigration" else "",
                                  headers={"content-type": "text/html"})

        with httpx.Client(transport=httpx.MockTransport(handler)) as client, patch(
            "src.services.service_discovery.public_dns", return_value=True
        ), patch("src.services.service_discovery.time.sleep"):
            rows = candidates_from_sources(
                [Source(root, "ICELAND", "IS")], PublicFetcher(client, {host}),
                2, 5, {host}, life_event="immigration",
            )
        self.assertEqual(requests, ["/robots.txt", "/immigration", "/residence-permit"])
        self.assertEqual([row["url"].rsplit("/", 1)[-1] for row in rows[:3]],
                         ["residence-permit", "dvalarleyfi", "visa"])
        self.assertNotIn(f"https://{host}/login", {row["url"] for row in rows})
        self.assertEqual(rows[0]["source_root_url"], root)
        self.assertEqual(rows[0]["source_depth"], 0)
        self.assertTrue(rows[2]["link_in_navigation"])
        self.assertIn(f"https://{host}/other", {row["url"] for row in rows})

    def test_large_html_budget_is_bounded(self) -> None:
        """Read a directory larger than the old limit, but never accept partial HTML."""
        body = "<script>" + ("x" * 600_000) + '</script><a href="/school">School</a>'

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/robots.txt":
                return httpx.Response(404)
            return httpx.Response(200, text=body, headers={"content-type": "text/html"})

        with httpx.Client(transport=httpx.MockTransport(handler)) as client, patch(
            "src.services.service_discovery.public_dns", return_value=True
        ), patch("src.services.service_discovery.time.sleep"):
            host = "portal.example.gov"
            url = f"https://{host}/"
            small = PublicFetcher(client, {host}, max_html_kib=512)
            self.assertIsNone(small.get(url))
            self.assertEqual(small.observations[url], "size_limit")
            large = PublicFetcher(client, {host}, max_html_kib=2048)
            self.assertEqual(large.get(url).links, [("/school", "School")])
            self.assertEqual(large.observations[url], "fetched")
            with self.assertRaises(ValueError):
                PublicFetcher(client, {host}, max_html_kib=4097)

    def test_review_exclusions_do_not_exclude_sibling_paths(self) -> None:
        """Decided URLs and original redirect links are excluded, pending rows are not."""
        row = candidate()
        row["linked_url"] = "https://alias.example.gov/old"
        sibling = dict(row, url="https://services.example.gov/pension", review_status="pending")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review.json"
            write_json(path, {"country": "ICELAND", "candidates": [row, sibling]})
            self.assertEqual(exclude_reviewed([path], "ICELAND"), {row["url"], row["linked_url"]})
            with self.assertRaises(ValueError):
                exclude_reviewed([path], "CANADA")

    def test_inventory_coverage_counts_unique_reviewed_seed_urls(self) -> None:
        """Separate current seeded evidence, legacy unmapped URLs and municipal scope."""
        row = dict(candidate(), operator="municipality", public_access="public",
                   priority="essential", jurisdiction="IS:akureyri")
        national = dict(row, url="https://services.example.gov/health", jurisdiction="IS",
                        life_events=["health"])
        removed = dict(row, url="https://services.example.gov/removed", life_events=["justice"])
        login = dict(row, url="https://services.example.gov/login", public_access="login_only",
                     life_events=["identity"])
        legacy = "https://services.example.gov/legacy"
        urls = {row["url"], national["url"], login["url"], legacy}
        reviewed = [row, row, national, removed, login]
        report = inventory_review_coverage(reviewed, urls)
        self.assertEqual(report["country_seed_urls"], 4)
        self.assertEqual(report["reviewed_seed_urls_in_scope"], 2)
        self.assertEqual(report["unmapped_country_seed_urls"], 2)
        self.assertEqual(report["reviewed_urls_by_life_event"]["birth_parenthood"], 1)
        self.assertEqual(report["reviewed_essential_urls_by_life_event"]["health"], 1)
        self.assertIn("justice", report["life_events_without_reviewed_seed_evidence"])
        self.assertIn("identity", report["life_events_without_reviewed_seed_evidence"])
        municipal = inventory_review_coverage(reviewed, urls, jurisdiction="IS:akureyri")
        self.assertEqual(municipal["reviewed_seed_urls_in_scope"], 1)
        self.assertIsNone(municipal["unmapped_country_seed_urls"])
        self.assertEqual(municipal["reviewed_urls_by_life_event"]["health"], 0)

    def test_service_kind_suggestions_and_gap_counts(self) -> None:
        """Only recognized service-kind labels are kept; coverage counts URLs, not hosts."""
        row = candidate()
        proposal = {"site_type": "public_transaction", "life_events": ["birth_parenthood"],
                    "evidence": "Register a birth", "service_kind": "transaction"}
        row.update(review_suggestion(json.dumps(proposal), row))
        self.assertEqual(row["service_kind"], "transaction")
        self.assertEqual(review_suggestion(json.dumps(dict(proposal, service_kind="made_up")),
                                           row)["service_kind"], "unknown")
        summary = review_summary([row, row])
        self.assertEqual(summary["unique_candidate_urls"], 1)
        self.assertEqual(summary["life_events"]["birth_parenthood"], 1)
        self.assertIn("immigration", summary["life_events_without_suggestions"])

    def test_akureyri_source_provenance(self) -> None:
        """Select exactly the curated municipal source with subnational provenance."""
        sources = load_sources(Path("data/discovery/service_sources.json"), "ICELAND", "IS:akureyri")
        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0].url, "https://www.akureyri.is/")
        self.assertEqual(sources[0].subnational, ({"code": "IS:akureyri", "name": "Akureyri"},))


    def test_akureyri_stage_and_report_offline(self) -> None:
        """Exercise the Mac command's source, caps, local model and report without live requests."""
        host = "www.akureyri.is"
        root = f"https://{host}/"
        model_requests = []
        web_requests = []

        def web_handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.host, host)
            web_requests.append(request.url.path)
            if request.url.path == "/robots.txt":
                return httpx.Response(404)
            html = ('<main>' + "".join(
                f'<a href="/school-{i}">School application {i}</a>' for i in range(10)
            ) + '</main>' if request.url.path == "/" else "<h1>School application</h1>")
            return httpx.Response(200, text=html, headers={"content-type": "text/html"})

        def model_handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.host, "127.0.0.1")
            if request.url.path == "/v1/models":
                return httpx.Response(200, json={"data": [{"id": "small"}]})
            model_requests.append(request.url.path)
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({
                "site_type": "public_transaction", "service_kind": "transaction",
                "operator": "municipality", "priority": "important", "public_access": "public",
                "life_events": ["education"], "evidence": "School application",
            })}}]})

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "akureyri.json"
            command = ["discover_services", "stage", "--country", "ICELAND",
                       "--jurisdiction", "IS:akureyri", "--model", "small",
                       "--model-revision", "test-local", "--max-pages", "1",
                       "--limit", "8", "--paths-per-host", "6", "--max-html-kib", "2048",
                       "--target-host", host, "--confirm-source-terms", "--confirm-target-terms",
                       "--output", str(output)]
            with patch("sys.argv", command):
                args = parse_args()
            inventory = {host: {root, root + "school-0"}}
            model = httpx.Client(transport=httpx.MockTransport(model_handler))
            web = httpx.Client(transport=httpx.MockTransport(web_handler))
            with patch("src.cli.discover_services.httpx.Client", side_effect=[model, web]), \
                    patch("src.cli.discover_services.existing_inventory", return_value=inventory), \
                    patch("src.cli.discover_services.LOCAL_DIR", Path(directory)), \
                    patch("src.cli.discover_services.api_headers", return_value={}), \
                    patch("src.services.service_discovery.public_dns", return_value=True), \
                    patch("src.services.service_discovery.time.sleep"), redirect_stdout(io.StringIO()):
                stage(args)
            review = json.loads(output.read_text())
            self.assertEqual(review["discovery_limits"]["paths_per_host"], 6)
            self.assertEqual(review["summary"]["life_events"]["education"], 6)
            self.assertEqual(len(model_requests), 6)
            self.assertNotIn("/school-0", web_requests)
            self.assertTrue(all(row["review_status"] == "pending" for row in review["candidates"]))
            self.assertTrue(all(row["target"]["status"] == "fetched" for row in review["candidates"]))
            self.assertTrue(all(row["jurisdiction"] == "IS:akureyri" for row in review["candidates"]))
            with patch("src.cli.discover_services.existing_inventory", return_value=inventory), \
                    redirect_stdout(io.StringIO()) as stdout:
                report_review(output)
            report = json.loads(stdout.getvalue())
            self.assertEqual(report["source_status"], {"fetched": 1})
            self.assertEqual(report["inventory_review_coverage"]["jurisdiction"], "IS:akureyri")
            self.assertEqual(report["inventory_review_coverage"]["country_seed_urls"], 2)


if __name__ == "__main__":
    unittest.main()
