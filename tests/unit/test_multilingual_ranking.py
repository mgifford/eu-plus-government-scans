"""Regression checks for multilingual ranking and bounded sweep exploration."""
from __future__ import annotations

import hashlib
from typing import Any

import pytest

from src.glossary.life_event_ranking import (
    LANGUAGE_PACKS, RANKING_VERSION, ranking_hints,
)
from src.services.inventory_sweep import Reviewed, discover_links
from src.services.service_discovery import (
    LIFE_EVENTS, LinkParser, Source, candidate_score, pending_export,
)

COUNTRY = "DENMARK"
ROOT = "https://public.example.gov/"


def row(label: str, language: str | None, path: str = "/service") -> dict[str, Any]:
    """Create one evidence row for exact ranking comparisons."""
    return {
        "anchor_text": label, "source_language": language,
        "url": ROOT.rstrip("/") + path,
    }


def source_for_slot(explore: bool) -> str:
    """Find a stable URL in or outside the two-slot exploration sample."""
    for index in range(100):
        url = ROOT + f"source-{index}"
        slot = int.from_bytes(hashlib.sha256(url.encode()).digest()[:4], "big") % 5
        if (slot < 2) == explore:
            return url
    raise AssertionError("No suitable deterministic sample")


def test_starter_packs_cover_all_life_events() -> None:
    """Every official EU language and the five additional packs have hints."""
    official = set("bg hr cs da nl en et fi fr de el hu ga it lv lt mt pl pt ro sk sl es sv".split())
    assert set(LANGUAGE_PACKS) == official | {"is", "no", "lb", "ca", "cy"}
    for language, pack in LANGUAGE_PACKS.items():
        assert set(pack["topics"]) == set(LIFE_EVENTS)
        assert all(pack[key] for key in ("actions", "boilerplate", "sign_in"))
        for event, terms in pack["topics"].items():
            assert terms
            assert ranking_hints(terms[0], "/", language, event)[0] == 2


@pytest.mark.parametrize(("language", "service", "navigation"), [
    ("da", "Boligstøtte", "Læs mere"),
    ("nl", "Huurtoeslag", "Lees meer"),
    ("lb", "Gesondheet", "Méi liesen"),
    ("ca", "Habitatge", "Llegir més"),
    ("cy", "Pensiwn", "Darllen mwy"),
    ("nb", "Bostøtte", "Les mer"),
    ("nn", "Bustad", "Les meir"),
    ("fr-CA", "Aide au logement", "En savoir plus"),
    ("pl", "Dodatek mieszkaniowy", "Czytaj więcej"),
])
def test_service_outranks_generic_navigation(
    language: str, service: str, navigation: str,
) -> None:
    """The local language and compound services outrank generic link labels."""
    assert candidate_score(row(service, language)) > candidate_score(row(navigation, language))


def test_mixed_and_unknown_language_and_normalized_paths() -> None:
    """Never exclude an unrecognized or missing language; match precise slugs."""
    assert candidate_score(row("Huurtoeslag", "da"))[1] == 1
    assert candidate_score(row("Boligstøtte", None))[1] == 1
    assert candidate_score(row("Læs mere", "da", "/boligstoette"))[1] == 2
    assert candidate_score(row("Read more", "fr", "/aide-au-logement"))[1] == 2
    assert candidate_score(row("unemployment", "en"), "employment")[1] == 2
    assert candidate_score(row("arbejdsløshed", "da"), "health")[1] == 0
    assert candidate_score(row("notaxxx", "en"), "taxation")[1] == 0
    assert candidate_score(row("申請", "ja"))[1] == 0


@pytest.mark.parametrize("explore", [False, True])
def test_sweep_selects_same_host_paths_or_bounded_exploration(explore: bool) -> None:
    """One best service is protected; both may be on the same host."""
    source_url = source_for_slot(explore)
    page = LinkParser()
    page.feed(
        '<html lang="da"><a href="/boligstotte">Boligstøtte</a>'
        '<a href="/job">Ansøg om dagpenge</a>'
        '<a href="https://unknown.example.gov/other">申請</a>'
        '<a href="https://other.example.gov/read">Læs mere</a>'
        '<a href="/login">Log ind</a>'
        '<a href="/privacy-policy">Privacy policy</a></html>'
    )
    source = Source(source_url, COUNTRY, "unknown")
    args = (source, page, {"public.example.gov": {source_url}}, {source_url},
            set(), Reviewed(set(), set(), set()))
    result = discover_links(*args, 2)
    assert len(result) == 2
    assert result[0]["url"].endswith("/job")
    assert result[0]["ranking_selection"] == "ranked"
    if explore:
        assert result[1]["url"] == "https://unknown.example.gov/other"
        assert result[1]["ranking_selection"] == "exploration"
    else:
        assert result[1]["url"].endswith("/boligstotte")
        assert result[1]["domain"] == result[0]["domain"]
    assert discover_links(*args, 2) == result
    assert discover_links(*args, 1)[0]["url"] == result[0]["url"]
    assert all(item["ranking_version"] == RANKING_VERSION for item in result)
    exported = pending_export({"country": COUNTRY, "candidates": result})
    assert exported["candidates"][1]["ranking_selection"] == result[1]["ranking_selection"]
    assert exported["candidates"][0]["ranking_version"] == RANKING_VERSION


def test_unknown_language_remains_eligible() -> None:
    """No language pack or hint is necessary for a link to be considered."""
    page = LinkParser()
    page.feed('<html lang="ja"><a href="/service">申請</a></html>')
    result = discover_links(
        Source(ROOT, COUNTRY, "unknown"), page, {}, {ROOT}, set(),
        Reviewed(set(), set(), set()), 2,
    )
    assert [item["url"] for item in result] == [ROOT + "service"]
