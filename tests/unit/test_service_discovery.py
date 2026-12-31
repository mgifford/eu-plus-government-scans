"""Offline regression tests for local discovery and reviewed seed promotion."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from src.services.service_discovery import (
    LinkParser,
    PublicFetcher,
    Source,
    candidates_from_sources,
    classify,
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
        requests = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(str(request.url))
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
        self.assertTrue(all("official.example.gov" in url for url in requests))
        self.assertEqual(len(requests), 3)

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


if __name__ == "__main__":
    unittest.main()
