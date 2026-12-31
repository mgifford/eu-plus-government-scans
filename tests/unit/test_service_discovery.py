"""Offline regression tests for local discovery and reviewed seed promotion."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from src.cli.discover_services import replay_candidates, load_sources
from src.services.service_discovery import (
    LinkParser,
    PublicFetcher,
    Source,
    candidates_from_sources,
    classify,
    inspect_candidate,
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

    def test_parser_ignores_scripts(self) -> None:
        """Do not treat script content as links."""
        parser = LinkParser()
        parser.feed('<title>Public services</title><script>fake</script><a href="/birth">Birth service</a>')
        self.assertEqual(parser.links, [("/birth", "Birth service")])
        self.assertEqual(parser.title, "Public services")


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


if __name__ == "__main__":
    unittest.main()
