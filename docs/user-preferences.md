---
title: Browser User Preferences & Design Systems
layout: page
---

# Browser user preferences and design-system adoption

EN 301 549 v4.1.1 introduced clause **9.7 — user preferences for web pages**:
a page must not block or explicitly override the modes in which the browser
presents it according to the user's own settings (colour filters, contrast,
text size, pointer size, text cursor, reduced motion), unless that is
essential to the content. The page below tracks two related questions across
the government sites in this corpus:

1. **How many pages show evidence of respecting browser-set preferences** —
   CSS media features like `prefers-color-scheme`, `prefers-reduced-motion`,
   `prefers-contrast`, `forced-colors`, and the `color-scheme` property, plus
   script-side theme switchers (`matchMedia`, `data-theme`).
2. **Which design systems those sites use** — a curated registry of
   government design systems, brand identities, and their adoption
   signatures, because a design system that handles preference support
   correctly propagates it to every site that adopts it.

<!-- USER_PREFERENCES_STATS_START -->

_Stats as of 2026-12-28 03:30 UTC | last scan: 2026-12-24 | schema: 2.0-p0-history-semantics_

**Browser user preferences and design-system adoption (latest attempt)**

**15,987** of **87,696** available pages attempted (**18.2%** corpus coverage)
**14,812** of **15,987** attempted pages were reachable on their latest attempt (**92.7%**)
**14,812** of **15,987** attempted pages have a usable latest observation (**92.7%**); **0** are stale/unconfirmed (failed or errored latest attempt after prior usable evidence); **1,175** are unreachable with no prior usable evidence
**12,738** of **14,812** usable latest observations had at least one stylesheet checked (**86.0%**; full-page completeness is `unknown_legacy`)
**7,478** of **14,812** usable latest observations show at least one positive user-preference signal (**50.5%**; **7,478** ever seen across all scans)
Pages containing an explicit override candidate (`forced-color-adjust: none`) in their latest usable observation: **2,019** (**0** stale/unconfirmed with prior candidate; **2,019** ever seen). Override evidence is a *risk signal* for manual review under EN 301 549 clause 9.7, not a confirmed failure and not counted as positive support.
Pages matching curated design-system HTML signatures in their latest usable observation: **517** (**517** ever seen)

> Registry coverage: **4** of **22** curated design-system entries have confirmed adoption signatures (**6** entries still need review). Systems without signatures cannot yet be measured for adoption.

---

## Signals detected (latest usable attempt vs historical ever-seen)

| Signal | Latest usable pages | % of usable latest | Ever-seen pages |
|--------|--------------------:|-------------------:|----------------:|
| Dark/light colour scheme (`prefers-color-scheme`) | 2,233 | 15.1% | 2,233 |
| Declared colour scheme (`color-scheme`) | 904 | 6.1% | 904 |
| Reduced motion (`prefers-reduced-motion`) | 6,840 | 46.2% | 6,840 |
| Increased contrast (`prefers-contrast`) | 1,841 | 12.4% | 1,841 |
| Reduced transparency (`prefers-reduced-transparency`) | 6 | 0.0% | 6 |
| Forced colours / high contrast (`forced-colors`) | 2,192 | 14.8% | 2,192 |

Latest counts include only URLs whose newest scan attempt was reachable without page-level errors (`latest_attempt_usable`). Override property `forced-color-adjust` is excluded from positive signals. Ever-seen counts show historical presence across all stored scan rows and must not be read as current state. Attribution (HTML vs first-party CSS vs third-party CSS) is stored per observation in JSON `feature_sources`.

---

## CSS tier status (latest attempt)

| Status | Pages |
|--------|------:|
| All listed stylesheets checked (legacy completeness unknown) | 7,751 |
| Partial or capped stylesheets checked | 4,987 |
| Stylesheets listed, none checked | 128 |
| No linked stylesheets listed | 1,946 |
| CSS tier not run (latest attempt unreachable or errored) | 1,175 |

---

## Series break: latest attempt vs legacy historical union

Prior reports merged all scan rows per URL with logical OR, set union, and per-field maximums. That hid failed rescans and retained removed signals permanently. The table below keeps the legacy union calculation visible alongside the new latest-attempt metrics.

| Metric | Latest usable attempt | Ever-seen | Legacy union (pre-P0) |
|--------|----------------------:|----------:|----------------------:|
| Reachable | 14,812 | 14,812 | 14,812 |
| CSS tier checked | 12,738 | n/a | 12,738 |
| Positive signal pages | 7,478 | 7,478 | 7,631 |
| Override candidate pages | 2,019 | 2,019 | 2,019 |
| Design-system pages | 517 | 517 | 517 |

---

## Design systems and adoption

| Design system | Country | Type | Signatures | Latest matched | Ever seen |
|---------------|---------|------|-----------:|---------------:|----------:|
| [Austria Design System](https://design.austria.info/manual/en/design-system) (needs review) | Austria | design_system | not curated | 0 | 0 |
| [Digitale Huisstijl Antwerpen](https://digitalehuisstijl.antwerpen.be/) | Belgium | brand_identity | not curated | 0 | 0 |
| [Stijlgids Stad Gent](https://stijlgids.stad.gent/v6/) | Belgium | brand_identity | not curated | 0 | 0 |
| [Vlaanderen Design System](https://www.vlaanderen.be/vlaanderen-design-system) | Belgium | design_system | not curated | 0 | 0 |
| [Design System České republiky](https://designsystem.gov.cz/zaciname/for-developers.html) | Czechia | design_system | not curated | 0 | 0 |
| [Designsystem.dk](https://designsystem.dk/) | Denmark | design_system | not curated | 0 | 0 |
| [Helsinki Design System](https://hds.hel.fi/) (needs review) | Finland | design_system | yes | 0 | 0 |
| [Suomi.fi Design System](https://designsystem.suomi.fi/) | Finland | design_system | not curated | 0 | 0 |
| [Système de Design de l'État](https://www.systeme-de-design.gouv.fr/version-courante/fr) | France | design_system | yes | 507 | 507 |
| [Angie Design System](https://digitalservicebund.github.io/angie/) | Germany | design_system | not curated | 0 | 0 |
| [Government Digital Services Design Guide](https://guide.services.gov.gr/) (needs review) | Greece | design_system | not curated | 0 | 0 |
| [Government Design System (Hungary)](https://services.gov.hu/design-system) | Hungary | design_system | not curated | 0 | 0 |
| [Accessibilité public.lu](https://accessibilite.public.lu/en/index.html) (needs review) | Luxembourg | accessibility_guide | not curated | 0 | 0 |
| [NL Design System](https://nldesignsystem.nl/) (needs review) | Netherlands | design_system | yes | 2 | 2 |
| [DESY Design System](https://desy.aragon.es/) | Spain | design_system | not curated | 0 | 0 |
| [Dintel Design System](https://dintel.redsara.es/) | Spain | design_system | not curated | 0 | 0 |
| [Sharing Sweden Brand Identity](https://sharingsweden.se/the-sweden-brand/brand-visual-identity) | Sweden | brand_identity | not curated | 0 | 0 |
| [GOV.UK Design System](https://design-system.service.gov.uk/) | United Kingdom | design_system | yes | 8 | 8 |
| [EU Web Guide Design System](https://op.europa.eu/en/web/webguide/design-system) | n/a | design_system | not curated | 0 | 0 |
| [EUAA Design System](https://www.euaa.europa.eu/design_system/index.html) | n/a | design_system | not curated | 0 | 0 |
| [European Commission Component Library](https://ec.europa.eu/component-library/) | n/a | design_system | not curated | 0 | 0 |
| [zeroheight design systems documentation](https://zeroheight.com/1be481dc2/p/218cab-design-systems) (needs review) | n/a | design_system | not curated | 0 | 0 |

**Latest matched** is the number of pages whose latest usable attempt contains that system's HTML adoption signatures (class prefixes, asset paths). **Ever seen** counts matches across any historical scan row. An empty signature list means adoption is not yet measurable for that entry. Registry source: [`data/design-systems.yaml`](https://github.com/mgifford/eu-plus-government-scans/blob/main/data/design-systems.yaml).

---

## User-preference signals by country (latest attempt)

| Country | Attempted | Available | Usable latest | Stale | CSS checked | Signal pages | Signal % of usable | Override risk | Design-system pages |
|---------|----------:|----------:|--------------:|------:|------------:|-------------:|-------------------:|--------------:|--------------------:|
| Austria | 822 | 822 | 748 | 0 | 720 | 545 | 72.9% | 0 | 3 |
| Belgium | 1,329 | 1,329 | 1,192 | 0 | 1,064 | 413 | 34.6% | 6 | 3 |
| Bulgaria | 353 | 353 | 295 | 0 | 223 | 111 | 37.6% | 0 | 0 |
| Canada | 4,469 | 4,469 | 4,217 | 0 | 3,553 | 1,631 | 38.7% | 74 | 9 |
| Croatia | 257 | 257 | 252 | 0 | 178 | 81 | 32.1% | 0 | 1 |
| Czechia | 866 | 866 | 774 | 0 | 664 | 380 | 49.1% | 9 | 8 |
| Denmark | 1,536 | 1,536 | 1,492 | 0 | 1,313 | 907 | 60.8% | 7 | 22 |
| Estonia | 401 | 401 | 380 | 0 | 336 | 247 | 65.0% | 4 | 3 |
| Finland | 199 | 199 | 187 | 0 | 122 | 75 | 40.1% | 5 | 0 |
| France | 5,755 | 10,009 | 5,275 | 0 | 4,565 | 3,088 | 58.5% | 1,914 | 468 |
| **Total** | **15,987** | **87,696** | **14,812** | **0** | **12,738** | **7,478** | **50.5%** | **2,019** | **517** |

---

## How to read these numbers

Signals are collected from the page HTML (inline styles, `<meta name="color-scheme">`, `matchMedia` scripts) and from fetched stylesheets (capped at 6 per page; shared CSS is cached). They are evidence of effort, **not** EN 301 549 v4.1.1 clause 9.7 conformance: a page with no media query can still comply, and a page with one can still break in forced-colours mode. Only manual testing can clear a site. Legacy rows carry unknown full-page completeness and use regex matching that can capture comments, code samples, or vendor rules.

Machine-readable results: [user-preferences-data.json](https://github.com/mgifford/eu-plus-government-scans/actions/workflows/generate-scan-progress.yml) (`by_url` carries `latest_attempt`, `latest_usable`, `ever_seen`, and `legacy_union` for every attempted URL so every aggregate above can be independently recomputed) and `user-preferences-data.csv` (same rows, one per URL, latest-attempt boolean columns plus historical ever-seen columns), both published as workflow artifacts.

Integration design: [user-preferences-integration.md](user-preferences-integration.md).

<!-- USER_PREFERENCES_STATS_END -->

## What this scan measures (and what it does not)

**These are signals of effort, not conformance verdicts.**

- Clause 9.7 is a *do not override* rule. A page with no media queries can
  still comply, and a page whose stylesheet mentions `prefers-color-scheme`
  can still break in forced-colours mode. Only manual testing with the real
  settings (contrast themes, reduce motion, dark mode, 200% zoom) can clear
  a site.
- Detection runs in two tiers: the page HTML (inline styles,
  `<meta name="color-scheme">`, inline scripts), and the page's linked
  stylesheets (capped per page, cached across the run). Pages whose
  stylesheets could not be fetched are reported separately — a "signal %"
  computed over a corpus where the CSS tier never ran would understate
  support, so the CSS-tier coverage is published alongside the counts.
- `forced-color-adjust: none` is recorded as an **override risk** because
  clause 9.7's NOTE 4 names that property as the way a page overrides user
  settings. It can be legitimate (a colour swatch where the colour *is* the
  information); it flags a page for manual review, it does not fail it.
- Design-system adoption is matched from curated signatures
  (`data/design-systems.yaml`). Entries with no confirmed signature cannot be
  measured for adoption — that gap is published as registry coverage rather
  than reported as zero adoption.

## Machine-readable data

- **`user-preferences-data.json`** — `summary`, `by_country`,
  `design_system_registry`, and a `by_url` array with one row per scanned
  URL (features, per-origin `feature_sources`, override signals, matched
  design systems). Every aggregate above is recomputable by grouping these
  rows.
- **`user-preferences-data.csv`** — the same rows as a flat file with one
  boolean column per signal, UTF-8 BOM for spreadsheets.

Both files are uploaded as GitHub Actions workflow artifacts by the
[generate-scan-progress workflow](https://github.com/mgifford/eu-plus-government-scans/actions/workflows/generate-scan-progress.yml),
not committed to the repository.

## Related pages

- [User-Preference Integration Design (P0)](user-preferences-integration.md) — shared Open Scans detector audit, benchmarks, and migration plan
- [Accessibility Statements](accessibility-statements.md) — which pages publish an accessibility statement
- [Lighthouse Results](lighthouse-results.md) — automated accessibility scores
- [Dependency Matrix](dependency-matrix.md) — third-party dependencies by country
