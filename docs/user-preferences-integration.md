---
title: User-Preference Detector Integration Design (P0)
layout: page
---

# User-preference detector integration design (P0)

This document records the P0 audit and integration plan for reusing the shared
Open Scans user-preference detector in `eu-plus-government-scans` (roadmap
issue `#167`, P0 issue `#168`, upstream `mgifford/open-scans#554` and `#555`).

**Status:** P0 (`#168`, PR `#172`) is merged on `main` (`454f3043`). Upstream
`open-scans#555` is now closed via `open-scans#567` (`0a868300`), publishing a
repository-local P0 contract (`user-preferences/1` and
`user-preference-evidence/1`) with no prototype code copied. P1 (`#169`) still
waits on `open-scans#556` and `#557` plus an agreed cross-repository package
and ownership boundary.

## Pinned upstream references

### Released P0 contract (clean-room, no prototype code)

- **Repository and commit:** `mgifford/open-scans@0a868300` (PR `#567`, closes `#555`, merged 2026-12-27)
- **Registry:** `scanner/data/user-preferences.json` (`schemaVersion: "user-preference-registry/1"`, `registryVersion: "user-preferences/1"`, 20 stable preference rows)
- **Evidence schema:** `scanner/schemas/user-preference-evidence.schema.json` (`user-preference-evidence/1`, JSON Schema 2020-12)
- **Validator/normalizer:** `scanner/user-preference-evidence.mjs` (pure ESM module, repo-local only per `docs/adr/ADR-001-user-preference-evidence-contract.md`)
- **Guide:** `docs/USER-PREFERENCE-EVIDENCE.md`
- **Controlled vocabularies:**
  - `preferenceId` (20): `colorScheme`, `forcedColors`, `contrast`, `reducedMotion`, `reducedTransparency`, `reducedData`, `monochrome`, `typography`, `zoom`, `textSpacing`, `focus`, `pointer`, `textCursor`, `colorFilters`, `autoplay`, `language`, `regionalFormatting`, `units`, `readingMode`, `personalization`
  - `confidenceLevels`: `observed`, `candidate`
  - `inspectionOutcomes`: `observed`, `not-observed`, `partial`, `not-run`, `unsupported`, `error`, `not-applicable`
  - `mechanisms`: `css-media`, `css-declaration`, `css-source`, `html-attribute`, `html-control`, `script-token`, `runtime-call`, `http-request`, `http-response`, `browser-environment`, `platform-setting`, `manual-observation`
- **Key ADR-001 constraints:** EN 301 549 v4.1.1 clause 9.7/C.9.7 is recorded once as clause-wide context, not per preference; no pass/fail/score/severity fields; `observationId` stays separate from `a11y/pattern/v1` and `a11y/occurrence/v1` fingerprints; `redaction` tracks removed `userinfo`, `query`, and `fragment` components.
- **Upstream tracker status (checked 2026-12-27):** `open-scans#555` is closed; `#554`, `#556` (passive detector), and `#557` (language/locale) remain open with no open PRs.

### Earlier prototype archive (reference only, do not copy)

- **Repository and revision:** `mgifford/open-scans@32c4f47304fc88621defed068af7925edc08046b`
- **Prototype directory:** `docs/research/user-preferences-2026`
  (contains `README.md` and `user-preference-detector-2026.zip`)
- **Archive URL:** `https://github.com/mgifford/open-scans/raw/32c4f47304fc88621defed068af7925edc08046b/docs/research/user-preferences-2026/user-preference-detector-2026.zip`
- **Verified SHA-256:** `9dd81a21fd6728cd313ce734e1a55a06ef93793fc95ccfc72d2ac669748e23ef`
- **License status:** `ADR-001` confirms the archive has no license file and no external-distribution permission; `open-scans#567` explicitly did not reuse its code (`codeReused: false`).

The ZIP contains 8 files (87 KB uncompressed): `signals.mjs` (15.5 KB pure
detector), `probe.mjs` (Playwright runner), `fixtures.mjs` (local HTTP fixture
server), `signals.test.mjs`, `browser.test.mjs`, `README.md`,
`TEST-RESULTS.txt`, and `package.json`.

## P0 audit of the existing Python scanner

Audited `src/services/preference_scanner.py` against issue `#168`:

1. **Six positive signals (`PREFERENCE_FEATURES`):**
   `prefers-color-scheme`, `prefers-reduced-motion`, `prefers-contrast`,
   `prefers-reduced-transparency`, `forced-colors`, and `color-scheme`.
2. **Override separation:**
   `OVERRIDE_PROPERTY` (`forced-color-adjust`) is still matched inside
   `_find_features` so `feature_sources["forced-color-adjust"]` keeps origin
   attribution. In P0, `PreferenceScanResult.positive_features` and
   `PreferenceScanResult.has_preference_support` restrict positive support to
   `PREFERENCE_FEATURES`, and `forced-color-adjust: none` stays in
   `override_signals`. Override-only input no longer reports positive
   preference support.
3. **Raw-token false positives:**
   Both the current Python scanner and the prototype's `sourceSignals()` use
   regex matching over raw HTML/CSS text rather than an AST parser. HTML/CSS
   comments, escaped code samples, prose mentioning a feature name, data
   attributes, and unused vendor framework rules can all match.
4. **Host heuristic, not web origin:**
   `_same_origin` strips a leading `www.` prefix and compares hostnames only,
   ignoring scheme and effective port. True origin attribution is deferred to
   P1 (`#169`).
5. **Post-download CSS truncation:**
   `_apply_css_tier` slices `response.text[: self.max_css_bytes]` after
   downloading the full response body. Streaming byte caps before decoding are
   deferred to P1 (`#169`).
6. **Missing version and completeness metadata:**
   `url_preference_results` does not store detector version, registry hash,
   per-stylesheet HTTP status, or byte-truncation flags.

## Historical observation semantics and series break

Before P0, `_merge_page_record` in `src/cli/generate_preference_report.py`
combined all rows for `(country_code, url)` using logical OR for reachability,
set union for features/overrides/design systems, and per-field maximums. That
masked failed rescans and permanently retained removed signals and overrides.

P0 replaces that single merge with three distinct per-URL views ordered
deterministically by `(scanned_at, scan_id)`:

- **`latest_attempt`:** the newest scan row. Headline metrics (`total_reachable`,
  `total_latest_attempt_usable`, `total_css_checked`, `total_with_signals`,
  `total_with_override_risk`, `total_with_design_system`) derive solely from
  this view. Source counts and CSS coverage from different scans are never
  mixed.
- **`latest_usable`:** the newest reachable row with no page-level
  `error_message`. When a failed or errored attempt follows a usable scan,
  `evidence_status` is `stale_unconfirmed`, `latest_attempt_usable` is `false`,
  the latest error remains visible, and the dated prior observation is kept
  separate from current counts.
- **`ever_seen`:** cumulative historical union across all rows for the URL.
- **`legacy_union_summary`:** reproduces the pre-P0 union calculation so the
  series break against previously published numbers stays auditable.

### Baseline published before P0 (2026-12-26)

From `docs/user-preferences.md` (pre-P0 union method, no local `metadata.db`
committed in git):

- 15,987 of 87,696 available pages scanned (18.2% corpus coverage)
- 14,812 reachable (92.7%)
- 12,738 with at least one stylesheet checked (86.0%)
- 7,631 with at least one preference signal (51.5%)
- 2,019 with `forced-color-adjust: none` override candidate (1,914 in France)
- 517 matching curated design-system HTML signatures (4 of 22 entries have
  confirmed signatures; 6 entries flagged for review)

Because `data/metadata.db` lives only in GitHub Actions artifacts, the next run
of `generate-scan-progress.yml` will publish the first live P0 comparison
table showing latest-attempt counts alongside `legacy_union_summary`.

### Verified P0 dry run on live `preference-metadata` artifact (2026-12-24 DB)

Running the merged P0 `generate_preference_report.py` locally against the
`preference-metadata/metadata.db` artifact from `scan-preferences.yml` run
`51579094814` (7.8 MB SQLite, output kept out of git) produced:

| Metric | Pre-P0 union (`legacy_union_summary`) | P0 latest usable attempt | Delta |
| --- | ---: | ---: | ---: |
| Distinct URLs attempted | 15,987 | 15,987 | 0 (0 multi-attempt URLs yet) |
| Reachable / usable latest | 14,812 | 14,812 | 0 (`stale_unconfirmed`: 0; `unreachable_no_prior`: 1,175) |
| CSS tier checked | 12,738 | 12,738 | 0 |
| Positive signal pages | 7,631 (51.5%) | 7,478 (50.5%) | -153 (152 France, 1 Canada; all `forced-color-adjust` only) |
| Override candidate pages | 2,019 | 2,019 | 0 |
| Design-system pages | 517 | 517 | 0 |

CSS tier status breakdown (new in P0, `completeness` remains `unknown_legacy`):

- `all_listed_checked`: 7,751 (48.5%)
- `partial_or_capped`: 4,987 (31.2%)
- `not_applicable_no_stylesheets`: 1,946 (12.2%)
- `not_run` (unreachable): 1,175 (7.3%)
- `not_checked` (stylesheets listed, none fetched): 128 (0.8%)

### France override concentration (input for `#170`)

Of 2,019 `forced-color-adjust: none` pages corpus-wide, 1,914 (94.8%) are in
France across 766 distinct domains and 54 three-label parent host groups:

- **Source attribution:** 1,523 (79.6%) from `third_party_css` only, 382 from
  `first_party_css`, 6 from `html`, and 3 from both `first_party_css` and
  `html`.
- **Co-occurring positive signals:** 1,701 (88.9%) also carry `forced-colors`
  and 1,592 (83.2%) carry `prefers-color-scheme`. Only 282 (14.7%) matched
  the curated `Système de Design de l'État` HTML signature.
- **Top parent host groups (1,681 / 1,914 = 87.8%):**
  - `*.ent.auvergnerhonealpes.fr`: 1,303 pages across 507 domains (68.1% of France)
  - `*.ecollege.haute-garonne.fr`: 213 pages across 80 domains (11.1% of France)
  - `*.agriculture.gouv.fr`: 58 pages across 22 domains (also 56 of the 152 France override-only pages dropped from positive signal counts)
  - `*.gouv.fr`: 54 pages across 22 domains
  - `*.beta.gouv.fr`: 53 pages across 24 domains

The two regional school-portal platforms (`*.ent.auvergnerhonealpes.fr` and
`*.ecollege.haute-garonne.fr`) account for 1,516 of 1,914 France hits (79.2%)
and 75.1% of the entire corpus, matching the 1,523 `third_party_css`-only hits.
Do not treat these page counts as 1,914 independent defects or lower French
compliance.

### Pre-existing `check-links` failures noted on PR `#172`

`check-links` run `52038647899` reported 3 pre-existing external link errors in
`docs/user-preferences.md` (none introduced by PR `#172`):

- `https://digitalehuisstijl.antwerpen.be/` (403 Forbidden)
- `https://www.euaa.europa.eu/design_system/index.html` (404 Not Found)
- `https://www.systeme-de-design.gouv.fr/version-courante/fr` (403 Forbidden)

### Before/after fixture comparison

On the synthetic 4-URL unit test database
(`tests/unit/test_generate_preference_report.py`), where URL A changed from
`prefers-color-scheme` to `forced-colors`, URL B dropped an override-only
`forced-color-adjust: none` declaration (with legacy raw `forced-color-adjust`
stored in `features`), URL C timed out after a prior usable scan, and URL D was
always unreachable:

| Metric | Pre-P0 union (`legacy_union_summary`) | P0 latest usable attempt | P0 ever-seen |
| --- | ---: | ---: | ---: |
| Reachable | 3 | 2 | 3 |
| Usable latest | n/a | 2 (1 stale, 1 unreachable) | n/a |
| Positive signal pages | 3 (included raw override on B) | 1 (A only) | 2 (A and stale C) |
| Override candidate pages | 2 (B and stale C) | 0 | 2 (B and stale C) |

## Compatibility boundary

| Layer | `eu-plus-government-scans` | Open Scans prototype (`signals.mjs`) |
| --- | --- | --- |
| Runtime | Python 3.12 (local test env: Python 3.12.13) | Node >=22 (local test env: Node v22.23.5) |
| Network / scheduling | Async `httpx`, rate-limited weekly workflow (55 min, 90-day skip) | None in `signals.mjs`; Playwright in `probe.mjs` (opt-in only) |
| Pure detector | Regex over raw HTML/CSS, 6 positive + 1 override property | 20-entry `preferenceRegistry`, pure ESM exports, zero runtime deps |
| URL redaction | `src/lib/secret_redaction.py` (parameter-name + format redaction) | `safeUrl()` strips all query, hash, and credentials |
| Batch CLI | Existing Python CLI | None yet (library exports only) |

Prototype verification on this machine (Node v22.23.5):
`node --test signals.test.mjs` passed 16 of 16 pure unit tests (149 ms). The
17th test (local loopback HTTP fixture server) failed with `EPERM` connecting
to `127.0.0.1` inside the sandboxed test environment. Browser tests were not
run (Playwright/Chromium are not installed in this repo for preference scans).

## Benchmark: Python regex vs Node `signals.mjs`

Measured locally using synthetic fixtures (HTML: 6,636 bytes, CSS: 6,280 bytes,
Python 3.12.13, Node v22.23.5, single run per batch size):

| Batch size (`n`) | Python regex (ms) | Node cold batch JSONL (ms) | Node warm JSONL worker (ms) | Node cold per-URL (ms) |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1.60 | 42.34 | 0.69 | 33.6 |
| 10 | 15.62 | 38.40 | 4.68 | 348.6 |
| 100 | 151.56 | 61.03 | 28.82 | not run |
| 500 | 756.84 | 140.29 | 115.56 | not run |

**Caveat:** the two paths do not perform identical work. Python counts raw
regex occurrences across full HTML and CSS for origin attribution; the Node
benchmark called `sourceSignals()` (boolean token and CSS declaration checks),
`metadataSignals()`, and `summarize()` without CSSOM parsing or origin
attribution.

**Takeaway:** spawning Node once per URL adds ~34 ms of startup overhead per
page (~49 minutes of wasted process startup across 87,696 pages) and must not
be used. A single warm persistent Node worker or bounded JSONL batch invocation
eliminates startup cost and runs faster than the current Python regex loop on
this fixture.

## Planned integration decision (for P1, issue `#169`)

1. **Default choice:** reuse the reviewed, immutable Open Scans pure detector
   package via a **bounded persistent Node JSONL worker** (or bounded batch
   calls with length-limited stdin/stdout, timeouts, schema validation, and
   cancellation). Never spawn one Node process per URL, and never use `npx` or
   network installs during scans.
2. **Fallback choice:** if adding Node >=22 to `scan-preferences.yml` proves
   undesirable, build a thin Python adapter driven directly from the published
   Open Scans JSON registry (never a hand-maintained second mapping) and gate it
   on cross-language golden-fixture parity.
3. **Contract fields:** production adapters must translate the approved
   `open-scans#555` contract verbatim. Do not hardcode speculative upstream
   field names now. In the prototype, `signals.mjs` currently emits
   `{ preference, mechanism, evidence, source, confidence, kind }`, with `kind`
   in `implementation`, `metadata`, `environment`, `feature-present`,
   `weak-signal`, `override-candidate`, and `confidence` in `observed`,
   `candidate`. It does not yet emit schema version, registry hash, or
   per-rule completeness fields.

## Unknown, incomplete, and unsupported states

The P0 report layer uses these explicit values (to be mapped to the reviewed
upstream vocabulary in P1):

- `evidence_status`: `current`, `stale_unconfirmed`,
  `unreachable_no_prior_evidence`
- `html_tier_status`: `observed`, `error`, `unreachable`
- `css_tier_status`: `all_listed_checked`, `partial_or_capped`, `not_checked`,
  `not_applicable_no_stylesheets`, `not_run`
- `completeness`: `unknown_legacy` for all pre-P1 rows (never inferred from a
  populated feature array or `stylesheets_checked >= stylesheets_total`)
- `detector_version`: `legacy-regex-v1` for pre-P1 rows

## Storage, artifact ownership, and migration plan

- P0 makes **no schema changes** to `url_preference_results`. All historical
  rows remain intact.
- Artifact ownership in `src/lib/metadata_merge.py` stays unchanged:
  `"preference-metadata": ("url_preference_results",)`.
- P1 (`#169`) should use **additive** SQLite migrations (new nullable/defaulted
  columns or a companion table registered under `preference-metadata`) and
  include regression tests merging old and new artifacts.
- `generate_preference_report.py` keeps the existing workflow outputs
  (`docs/user-preferences.md`, `docs/user-preferences-data.json`,
  `docs/user-preferences-data.csv`) and stays in the existing
  `redact_secrets` step of `generate-scan-progress.yml`.

## License and dependency check

- **This repository:** AGPL-3.0-or-later (`LICENSE`).
- **Prototype `package.json`:** `"private": true`, no `license` field, no
  lockfile, `"engines": { "node": ">=22" }`, and `"devDependencies": { "playwright": "^1.62.1" }`.
- **`signals.mjs`:** zero runtime dependencies.
- **Gate before P1 vendoring or import:** confirm the license grant on the
  released Open Scans package, pin an immutable commit/tag and integrity hash,
  and keep Playwright out of the default weekly `scan-preferences.yml` job.
