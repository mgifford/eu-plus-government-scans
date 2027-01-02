"""Provisional multilingual link-ranking hints, never service classifications."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

RANKING_VERSION = "life-event-ranking-v2"
# All language packs are starter vocabulary, not native-speaker-validated
# coverage. English/Icelandic pilot terms and Danish/Dutch service compounds
# are included; future contributors can add any BCP 47 primary language.
LANGUAGE_PACKS = json.loads(
    Path(__file__).with_name("life_event_terms.json").read_text(encoding="utf-8")
)
LANGUAGE_ALIASES = {"nb": "no", "nn": "no"}


def normalized_words(text: str) -> str:
    """Fold Unicode/diacritics and punctuation into whole-word/phrase tokens."""
    folded = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(char for char in folded if not unicodedata.combining(char))
    return " ".join(re.findall(r"[^\W_]+", plain))


def _terms(values: list[str]) -> frozenset[str]:
    return frozenset(normalized_words(value) for value in values)


TOPICS = {
    lang: {event: _terms(words) for event, words in pack["topics"].items()}
    for lang, pack in LANGUAGE_PACKS.items()
}
ALL_TOPICS = {
    event: frozenset().union(*(pack.get(event, ()) for pack in TOPICS.values()))
    for event in {key for pack in TOPICS.values() for key in pack}
}
GLOBAL_TOPICS = frozenset().union(*ALL_TOPICS.values())
GLOBAL_ACTIONS = _terms([
    word for pack in LANGUAGE_PACKS.values() for word in pack["actions"]
])
GLOBAL_BOILERPLATE = _terms([
    word for pack in LANGUAGE_PACKS.values() for word in pack["boilerplate"]
])
GLOBAL_SIGN_IN = _terms([
    word for pack in LANGUAGE_PACKS.values() for word in pack["sign_in"]
])
PRIMARY_TOPICS = {
    lang: frozenset().union(*pack.values()) for lang, pack in TOPICS.items()
}
MAX_PHRASE_WORDS = max(
    len(phrase.split()) for phrase in GLOBAL_TOPICS | GLOBAL_ACTIONS
)


def _phrases(text: str) -> set[str]:
    """Build bounded contiguous phrases, avoiding a vocabulary scan per URL."""
    words = normalized_words(text).split()
    return {
        " ".join(words[start:start + size])
        for start in range(len(words))
        for size in range(1, min(MAX_PHRASE_WORDS, len(words) - start) + 1)
    }


def ranking_hints(
    label: str, path: str, language: str | None,
    life_event: str | None = None,
) -> tuple[int, bool, bool, bool]:
    """Return topic strength, action, boilerplate and sign-in hints.

    The observed page language is only a preference: mixed-language links
    are common, and any unrecognized language remains eligible for sampling.
    Match label and decoded path separately (no cross-boundary phrases).
    """
    lang = (language or "").split("-")[0].lower()
    lang = LANGUAGE_ALIASES.get(lang, lang)
    phrases = _phrases(label) | _phrases(path)
    primary = (TOPICS.get(lang, {}).get(life_event, frozenset())
               if life_event else PRIMARY_TOPICS.get(lang, frozenset()))
    global_topics = ALL_TOPICS.get(life_event, frozenset()) if life_event else GLOBAL_TOPICS
    topic = 2 if phrases & primary else 1 if phrases & global_topics else 0
    action = bool(phrases & GLOBAL_ACTIONS)
    normalized_label = normalized_words(label)
    boilerplate = normalized_label in GLOBAL_BOILERPLATE
    sign_in = normalized_label in GLOBAL_SIGN_IN or any(
        normalized_words(segment) in GLOBAL_SIGN_IN for segment in path.split("/")
    )
    return topic, action, boilerplate, sign_in
