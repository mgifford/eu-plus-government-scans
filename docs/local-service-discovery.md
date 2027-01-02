---
title: Local public service discovery
layout: page
---

# Local public service discovery

This optional, manually run tool supports [issue #160](https://github.com/mgifford/eu-plus-government-scans/issues/160).
It proposes public service entry points from authoritative government portals, organized by life events. It does not replace existing imports, validate institutional ownership automatically, or run in scheduled scans.

The goal is useful public service coverage, not an exhaustive DNS inventory. Record staff-only and infrastructure candidates in local review files, not active public-service seeds. Keep public authentication dependencies for future journey research; do not promote login-only pages.

## Scope and evidence

The source registry at `data/discovery/service_sources.json` identifies curated national, regional and municipal sources, starting with Iceland, the Netherlands, France, Canada, Ontario, Catalonia and Scotland. Toronto, Barcelona, Edinburgh and Reykjavík are municipal pilot sources. A source's affiliation is not necessarily the target's affiliation: reviewers must confirm it. Municipal suffix identifiers in this pilot are project-local, not ISO municipality identifiers. Expand the registry with official sources in reviewed PRs; prioritize large municipalities and meaningful service responsibilities.

The initial labels are a limited crosswalk inspired by the [OECD life-event framework](https://reforms-investments.ec.europa.eu/document/download/db0fd73b-d198-4784-9647-af7c7b182e85_cs?filename=Day%201%20-%20Insights%20from%20TSI%20project%20on%20user%20satisfaction%20-%20OECD.pdf), the [EU eGovernment Benchmark](https://digital-strategy.ec.europa.eu/en/library/digital-decade-2026-egovernment-benchmark-2026), [Government.nl](https://www.government.nl/themes/life-events) and [GovStack](https://govstack.global/news/the-case-for-international-collaboration-around-the-whole-of-government-approach-to-digital/). Full taxonomy mapping and CPSV-AP export are future work. Priority is a proposed citizen-impact category, not measured usage or criticality.

## Local setup

Use the repository's existing Python 3.12 environment and dependencies. Start your local llama.cpp router at `http://127.0.0.1:8080/v1`. Its aliases should include `small` and/or `large`. If authentication is enabled, the CLI reads the key from `~/.config/llama/api-key` or the file selected by `LLAMA_API_KEY_FILE`. It never sends that key to government websites. No cloud fallback exists.

Check the source terms and permitted AI-assisted use before running. The CLI requires explicit confirmation, observes robots.txt, fails closed if robots cannot be read, uses one request per second per approved hostname or slower, and reads only capped HTML. It follows at most three safe same-host source redirects. It does not execute scripts, submit forms or log in. DNS is checked for non-public addresses but not pinned; use only trusted source origins, not arbitrary websites.

An optional destination check fetches only exact hostnames explicitly supplied using `--target-host` (repeat per host) and requires `--confirm-target-terms`. Review the terms of each destination, including any redirect hosts, first. Redirects are capped, require HTTPS and must stay within the approved target hosts. Unapproved redirects are recorded but not followed. Unchecked, blocked and unavailable destinations remain review candidates, not evidence that a service is absent or invalid. A robots or JavaScript limitation can require manual verification. Only bounded, redacted public labels, titles and headings are retained. The model never controls the request URL.

## One batch at a time

From a clean checkout of the discovery branch (or main after merge):

```bash
python -m src.cli.discover_services stage \
  --country ICELAND --model small \
  --model-revision gpt-oss-20b-Q4_K_M \
  --max-pages 20 --limit 25 \
  --output .local-discovery/iceland-001.json \
  --confirm-source-terms
```

This stages at most 25 candidate URLs. The collector uses a bounded source crawl (depth two, within explicitly curated hostnames), extracts visible link labels and titles, and sends short evidence to the local model. It excludes common social media platforms and skips known exact URL entries. It ranks life-event and service-action links above generic navigation and obvious sign-in links, favoring substantive link context. In v3, the same per-host quota applies to new and existing hosts; a centralized portal is no longer restricted to three paths. Use `--paths-per-host 20` to allow twenty candidates on one host, or a smaller value when surveying many institutions. The default is 12, bounded to 1–100, and `--limit` always caps the whole batch. www variants share the quota but are only possible aliases, not proven duplicates; unrelated subdomains are distinct. Only HTTPS URLs without query strings are supported.

With `--life-event`, ranking and crawl order use link labels and destination paths matching the requested event, not just the source page topic. English and Icelandic keyword hints are intentionally incomplete; unmatched links remain eligible, and hints never establish the final classification. Sources and candidate evidence retain jurisdiction and source context. For large directories, `--max-html-kib` defaults to 2048 KiB and has a hard limit of 4096 KiB of decoded HTML per request. A larger response is omitted with `size_limit`, not silently truncated; the robots.txt cap, request delay, exact-host checks and depth bounds are unchanged. Stage output records the active limits and source status counts.

Source pages are fetched again on a subsequent run. Validated non-unknown suggestions are cached locally using the explicit model revision, new `life-events-v3` prompt version and evidence. Source observations distinguish HTTP status, unavailable robots, timeout, size limits and unsupported content.

### Iceland pilot, second pass

Retain the first review at `.local-discovery/iceland-001.json`. Reclassify the same cohort against the current prompt without reusing its classifications. The example allowlist concentrates on high-priority candidates plus a tax alias and its known destination. Remove any hosts whose terms you have not checked; omitted hosts remain pending and can be verified manually. Terms confirmation is the operator's responsibility, not a claim that the repository has pre-cleared them.

```bash
python -m src.cli.discover_services stage \
  --country ICELAND --model small \
  --model-revision gpt-oss-20b-Q4_K_M \
  --from-review .local-discovery/iceland-001.json \
  --limit 25 --output .local-discovery/iceland-002.json \
  --target-host www.tr.is \
  --target-host info.reykjavik.is \
  --target-host www.rsk.is \
  --target-host www.skatturinn.is \
  --target-host innskraning.rsk.is \
  --target-host www.vinnumalastofnun.is \
  --target-host www.skra.is \
  --target-host vefur.island.is \
  --target-host island.is \
  --target-host hms.is \
  --target-host www.112.is \
  --target-host www.hve.is \
  --target-host hvest.is \
  --target-host www.heilsuvera.is \
  --target-host www.heilsugaeslan.is \
  --confirm-source-terms --confirm-target-terms
```

The review preserves the original linked URL, observed target status and redirect chain, and distinguishes `new_domain`, `new_service_path`, `known_url` and `possible_www_alias`. If an allowed redirect reaches HTML at a known host, the final URL becomes the proposed entry, not a new domain. An unapproved redirect's destination can still be matched against the inventory, without claiming it was reached. Every proposal remains pending, even after a successful GET.

Review the JSON manually:

1. Verify the current canonical public entry point, institutional affiliation or official commissioning, administrative level and relevance. If the automated target check failed, use the browser and record what you actually verified. A source's affiliation is not necessarily the target's affiliation.
2. Correct `jurisdiction`, `subnational`, `site_type`, `service_kind`, `life_events`, `operator`, `public_access` and `priority` based on public evidence. Operator distinguishes government, municipality, commissioned provider, nonprofit, commercial and unknown. The optional v3 `service_kind` distinguishes `guidance` (information about a service), `eligibility_checker` (helps determine eligibility), `transaction` (starts or carries out a specific application, registration or booking), `directory`, `authentication` and `unknown`. This is separate from site type and public access. A checker or guidance page may be public even when the subsequent transaction requires login. Do not assign a function just from a label. Explicit directory and authentication kinds are not promoted; older v1/v2 reviews remain compatible. Public access distinguishes public, partly authenticated, login-only, unavailable and unknown. Priority is essential (rights, safety, basic needs or mandatory service), important (substantial practical benefit), supplementary (optional), or unknown. A government link, suffix or model opinion does not prove government ownership. A public entry point preceding authentication is valuable; a bare login is not a public scan target. Keep discovery directories and independent support organizations separate.
3. Set `review_status` to `approved` or `rejected` when decided. For accepted entries set `verified_public_url` to `true` and write a specific `review_note`. Ensure the URL and domain match the verified canonical destination. Preserve the original linked URL and source evidence; cite an exact excerpt of the anchor or observed destination title/headings. A manually verified source can be recorded in the review note. Do not copy model conclusions uncritically or include personal data or credentials. Unknown, non-government/non-commissioned and login-only classifications cannot be promoted in v2. A priority and at least one valid life-event label are required. The v1 review format remains supported for compatibility; prefer v2 for new data PRs.
4. Review the counts and compare the two runs; summary values at stage time are suggestions, not independent validation. Run `report` again after editing to calculate the current decisions. Review acceptance is approved / decided, with pending reported separately; even high acceptance does not prove completeness. Compare source availability, canonical duplicate count, approved essential-service count and approved life-event coverage. Track new service paths separately from new domains.

```bash
python -m src.cli.discover_services report --review .local-discovery/iceland-002.json
```

A fresh batch can target a coverage gap using curated sources:

```bash
python -m src.cli.discover_services stage \
  --country ICELAND --life-event retirement --model small \
  --model-revision gpt-oss-20b-Q4_K_M --max-pages 8 --limit 15 \
  --output .local-discovery/iceland-retirement-001.json \
  --confirm-source-terms
```

The selector filters the curated registry and prioritizes link-specific topic hints, not the model's inferred labels. An unsupported event needs an explicitly reviewed source first. Iceland's expanded registry includes life-event pages from the first pilot, the municipalities directory at Samband, and municipal portals already in the seed inventory. It is not a comprehensive national or municipal registry. Repeat `--exclude-review` with prior reviewed JSON files to skip decided URLs and their original linked URLs, not every path on the same host. Pending proposals remain eligible.

For regional and municipal sources, use `--jurisdiction IS:akureyri`, `--jurisdiction CA-ON`, `--jurisdiction ES-CT`, `--jurisdiction GB-SCT`, or a specific municipal source identifier such as `CA-ON:toronto`. All results still belong in the established country TOON file, not a new country file.

### Akureyri municipal pilot

After reviewing the terms for the source and exact target hostname, use a small broad municipal batch rather than selecting a national life-event category:

```bash
python -m src.cli.discover_services stage \
  --country ICELAND --jurisdiction IS:akureyri --model small \
  --model-revision gpt-oss-20b-Q4_K_M \
  --max-pages 12 --limit 25 --paths-per-host 20 --max-html-kib 2048 \
  --target-host www.akureyri.is \
  --output .local-discovery/iceland-akureyri-001.json \
  --confirm-source-terms --confirm-target-terms

python -m src.cli.discover_services report \
  --review .local-discovery/iceland-akureyri-001.json
```

Omit the target flags if you have not checked destination terms; source-only evidence can still be reviewed. External links remain uninspected unless separately allowlisted. Do not add a redirect hostname to the allowlist without checking its terms and legitimacy. The municipal source registry carries explicit subnational provenance, but affiliation still requires review.

`report` counts unique destination URLs per life event. It also reads committed review records under `data/discovery/reviews/` and matches approved, verified public entries to exact URLs still in the current country seed. The `inventory_review_coverage` object shows distinct reviewed URLs and reviewed essential URLs by event, gaps with no reviewed seed evidence, total country seed URLs, and unmapped country seed URLs. If a jurisdiction was requested, the reviewed evidence is filtered to that exact jurisdiction and the legacy unmapped denominator is not asserted. Not all life events are municipal responsibilities. No reviewed evidence is not proof of no service; legacy seed URLs may be relevant but unclassified. Local pending suggestions and approved-but-not-yet-seeded URLs remain separate from committed evidence. Source failures are reported alongside the batch, not treated as missing services.


## Language metadata and original evidence

The v5 prompt preserves the exact original-language `evidence` excerpt.
It permits explicit abstention when the supplied link evidence is insufficient.
Each new model suggestion has a separate `classification_outcome`: a valid
classification (`classified`), a legitimate abstention (`insufficient_evidence`),
a timeout, request error, empty response, invalid JSON, invalid schema,
evidence mismatch, or a sweep deadline that prevented calling the model
(`deadline_not_attempted`). Unknown ownership, access or other individual fields
do not themselves imply a failed inference. Actual calls record elapsed
milliseconds; stage cache hits are marked separately, not timed as fresh calls.
The sweep reports outcome counts at the end of every session; stage/report
also summarize outcomes. Sanitized exports retain only enumerated diagnostics
and bounded nonnegative timing, never exception messages or raw model output.
Historical unknown suggestions are reported as `legacy_unknown` when pending;
other records without diagnostics are `legacy_untracked`. No past cause can be
reconstructed from the old collapsed value. Existing checkpoints and
review packets remain usable; the changed prompt version intentionally
invalidates old stage cache keys, not the checkpoint. A valid abstention
does not cause an automatic retry or approval.

The
model can suggest `evidence_language` (a language tag) and `evidence_en`
(an English translation), with `translation_status: pending`. This is a
translation for review, not a quote from the government. Do not replace the
original excerpt. Confirm the translation and set `translation_status: reviewed`
before promotion; the reviewed record retains English only after this explicit
step. Set `translation_origin` to `source_english` when the original is already
English (the strings must match), `model_translation` for a checked local model
translation, or `reviewer_translation` for a reviewer-supplied translation.
Missing language or translation metadata is allowed for older reviews.

For each fetched referring page and target, the crawler captures the declared
HTML language (if present) and explicit `rel=alternate` / `hreflang` links.
The source and target metadata remain separate. Tags are normalized to lower
case and checked for basic syntax, not registry membership or linguistic accuracy.
Alternates are observed declarations, not fetched or verified translations.
No language tag or alternate links does not prove a site is monolingual. The
crawler never follows language alternate URLs just because they are declared.

The crawler also records separate `source_machine_translation_signals` and
`target_machine_translation_signals` for a few explicit Google Translate links
and widgets and known third-party translation widget scripts. The detection is
a bounded HTML observation; it neither runs nor tests the widget, follows its
links, or enumerates languages. Empty signals do not prove absence. A widget's
language menu is not evidence that the publisher maintains corresponding
language versions; third-party tools may also support publisher-reviewed
translations, so do not infer translation quality from a script alone.
Known Google Translate links are not selected as service candidates or language
alternates. Only verified, publisher-provided versions should count towards useful service
language coverage. Do not cite browser- or widget-translated wording as official
English; instead use reviewed translations with the original excerpt retained.

A reviewer may additionally supply `language_versions` entries with
`language`, `url`, `scope` (`site` or `service`), `status` (`advertised` or
`verified`), `publication_type` (`publisher_provided`, `machine_translation`,
or `unknown`) and `review_note`. Publisher-provided means the organization
publishes the text; it does not establish that a human translated it.
Record whether a language switcher only exposes a home page or the actual service
was independently verified. Do not count automated translation controls as
published language coverage. Do not claim that every service on a
multilingual domain is available in every language. For wording actually
published in English by the responsible organization, a reviewer may supply
`official_english` with its exact `url`, original English `evidence`, and
`review_note` describing verification and equivalence. Keep it separate from
the review translation. No translations or alternate URLs are automatically
added to the scan inventory.

The historical Akureyri evidence file is backfilled with Icelandic evidence
language and proposed English translations for maintainer PR review. The previous
crawl did not capture language declarations, so those fields remain null or empty.
The current indexed homepage advertises an English link; the destination has not
been independently confirmed. Do not interpret that as an English version of
every Akureyri service.

## Publish pending proposals for review

Avoid copying a long terminal transcript between devices. The new opt-in
`export` command creates a compact proposal queue from a complete local JSON
file, capped at 100 entries of one country. It retains safe HTTPS URLs, observed
redirect and language metadata, and bounded classification suggestions. It omits
page titles, headings, link labels, original/translated quotations, free-form
notes and other raw text; review the original locally or independently verify
public sources. The exported queue is not an approved promotion record and
does not change country seeds or bypass review.

From a clean checkout based on main (copy the original local JSON file into
your checkout if it is in a separate worktree):

```bash
git switch -c data/iceland-akureyri-proposals-001
python -m src.cli.discover_services export \
  --review .local-discovery/iceland-akureyri-001.json \
  --output data/discovery/proposals/iceland-akureyri-001.json
git diff --check
git add data/discovery/proposals/iceland-akureyri-001.json
git diff --cached
git commit -m "Stage Akureyri discovery proposals for review"
git push -u origin HEAD
gh pr create --draft --base main --title "Review Akureyri service proposals" \
  --body "Pending discovery proposals; do not merge until reviewed."
```

Inspect the URL paths for personal identifiers before committing; structural URL
checks and redaction cannot guarantee removal of all personal information.
Do not commit the original local output or model cache. Review the draft, prepare
the evidence-backed data changes, and remove the temporary proposal queue from
the PR before merging. The export never invokes Git or GitHub automatically.

## Resumable inventory sweep (local, opt-in)

The `sweep_inventory` CLI removes the need to type lists of hostnames. It
selects existing country TOON URLs automatically, audits one exact URL at a
time, and can reuse the same fetched HTML as source evidence for new
life-event links. It writes **pending** review packets, never edits seeds,
applies exclusions, changes scheduled scans, pushes Git commits or calls a
hosted model. The first run should use a single country, such as Iceland.

From the repository root in the existing Python 3.12 environment:

```bash
python -m src.cli.sweep_inventory run \
  --country ICELAND --minutes 90 \
  --model small --model-revision gpt-oss-20b-Q4_K_M \
  --confirm-inventory-terms
```

Only confirm terms for the scope whose automated and AI-assisted access is
permitted. Inclusion in a seed file is not independent proof of permission;
respect site terms and robots requirements. No newly found hostname or
redirect destination is contacted automatically. Checks inherit the existing
public DNS, HTTPS, exact-host, robots, rate-limit and decoded-size controls.
Explicit authentication endpoints and reviewed exclusions are not requested;
a fetched page with a password, staff, login or parking hint is not mined for
links. This does not establish that the wider site is private. A robots
crawl delay above 30 seconds is recorded as deferred rather than disregarded.
The existing DNS verification is not a DNS-pinning guarantee.

The terminal streams one line per seed URL, its status, page language/title
when available, safe redirect observations, candidate classification and
English evidence suggestions, plus a session summary. Unclassified suggestions
are not approvals. Sources may be in any language. Ranking uses the
provisional, extensible [multilingual starter glossary](../src/glossary/life_event_terms.json):
all 24 official EU languages plus Icelandic, Norwegian (including nb/nn
aliases), Luxembourgish, Catalan and Welsh. Danish/Dutch service compounds
are included; further native-speaker validation and regional language packs
are tracked in issue #196. It prefers whole-word/phrase matches in the
declared source language, falls back to all packs for mixed/unknown language,
and never requires a lexical match. Diacritics and punctuation are normalized,
but inflections and compound variants require explicit terms. The glossary
is a ranking hint, not evidence of ownership, eligibility, public access,
or actual service coverage.

The sweep favors relevant paths even on the same host; host novelty is only
a relevance tie-breaker. When there are at least two slots, a deterministic
source-URL sample reserves one slot on approximately limit/5 of pages for
a meaningful unmatched link if available (roughly 20% of slots, not a
guaranteed share). The first ranked link is protected; generic navigation
and explicit sign-in hints do not qualify for exploration. Candidate rows
record ranking version and, for the sweep, ranked/exploration selection.
Older rows have no ranking version. The local model only sees bounded source-link evidence, not new
pages or raw HTML. Cross-host candidate jurisdiction and ownership remain
unverified. New link destinations are **not fetched**. The reviewer must
independently corroborate government affiliation, public access, life-event
relevance, language evidence and canonical paths before a TOON data PR.
Do not publish raw terminal logs or local evidence without inspection.

Each session chooses one country, roots first, then other existing paths. It
stops at the first of a soft 90-minute budget (configurable `--minutes 1..120`),
500 attempted URLs (`--max-urls 1..1000`), 1,000 pending link suggestions
(`--max-candidates 1..1000`), completion of that country, or Ctrl-C. The small
link sample per fetched page defaults to two (`--links-per-page 1..5`), ranked
without fetching destinations. The time limit is checked between URLs and
model calls; an in-flight request, DNS lookup or model completion may finish
after the deadline. This is a bounded sample, not exhaustive link discovery.
The session suggestion cap is deliberately separate from the 100-row limit
per exported review packet. For a longer session, use for example:

```bash
python -m src.cli.sweep_inventory run \
  --country DENMARK --minutes 90 --max-urls 1000 --max-candidates 500 \
  --model small --model-revision gpt-oss-20b-Q4_K_M \
  --confirm-inventory-terms
```

Explicit accessibility statements, privacy policies and cookie policies
observed on a fetched public page are recorded as audit-row
`metadata_links` with a kind and `not_fetched` status. They do not compete
for service-link ranking, trigger model calls, or count against the session
candidate cap. This uses conservative multilingual exact label and final
path-segment matching, not a blanket exclusion of accessibility, disability
or privacy-rights services. A separate metadata allowance retains the first
observed link of each kind per exact source hostname and country across
resumed sessions (up to three links per host). The root-first schedule favors
the site-wide declarations. Separate subdomains can have separate declarations.
Additional recognized links are still excluded from service suggestions.
This is a bounded sample: distinct policy pages within one host may be missed.
An observed link is not proof of statement validity or conformance.
No additional destination is requested. Sanitized exports retain only safe
URLs, fixed kinds and source language; local full exports retain the original
anchor text. The separate metadata observation count is reported at the end
of each session. Other uncertain links remain pending for review.

Completed attempts, including unavailable or deliberately skipped seed URLs,
and their suggestions are checkpointed together in
`.local-discovery/sweep.sqlite3`. The checkpoint uses exact URL identity rather
than offsets, so new seed URLs added during data PRs become eligible without
starting over. Completed source pages are not automatically re-ranked after
a vocabulary update because the older checkpoint did not keep unselected
links. For selective retests use a separate `--state` file and deduplicate
against existing proposals/reviews; do not discard the original. Offline
re-ranking of bounded future snapshots is tracked in issue #195.
Existing checkpoint files and session exports are compatible
with the new limits and optional metadata fields. Previously collected
suggestions are unchanged; the new filter applies to subsequent attempts.
Committed review records suppress previously reviewed removals
and exact retained audit URLs; unresolved retests remain eligible. Previous
review decisions are trusted only as recorded, not automatically overridden.
The checkpoint means **attempted**, not verified useful or accessible. To
reaudit a later time period or revisit blocked URLs, use a new `--state` path
before the `run` subcommand; do not delete the previous checkpoint. A separate
state is required for audit-only mode so it cannot consume discovery work:

```bash
python -m src.cli.sweep_inventory --state .local-discovery/audit-only.sqlite3 run \
  --country ICELAND --minutes 90 --audit-only --confirm-inventory-terms
```

Repeat the combined run from the same worktree to continue. Omit `--country`
when ready to choose the next incomplete country automatically (alphabetical
seed filename order); one country per run preserves review boundaries. The
checkpoint is locked against concurrent runs in the same file on macOS/Linux.
View human-readable overall progress and recent session IDs:

```bash
python -m src.cli.sweep_inventory status
```

At session completion, sanitized review packets are written to
`.local-discovery/sweep-runs/<session-id>/proposals/`. Each contains at most 100
rows of a single country, with separate packets for audits and new links;
these are compatible with the existing review/export conventions. Larger
sessions produce multiple 100-row packets, not larger individual packets.
The reviewed-data PR cap is unchanged. If the
process is interrupted or killed, previously committed rows can be exported
again from SQLite, even if the session never finished. For a full local review
preserving source text and model translation suggestions, export separately:

```bash
python -m src.cli.sweep_inventory export --run latest --local-full \
  --output-dir .local-discovery/sweep-full
```

After the tool is merged and the previous country data PR is reviewed, use a
clean branch based on main to export sanitized packets for the latest session:

```bash
git fetch origin
git switch --detach origin/main
git switch -c data/inventory-sweep-$(date -u +%Y%m%d-%H%M%S)
python -m src.cli.sweep_inventory export --run latest \
  --output-dir data/discovery/proposals
git status --short
git add data/discovery/proposals/
git diff --cached --stat
git commit -m "Stage inventory sweep review packets"
git push -u origin HEAD
gh pr create --draft --base main --title "Review local inventory sweep" \
  --body "Pending single-country audit and life-event link proposals; review before merging."
```

Inspect the sanitized URLs/paths before staging; keep the checkpoint, full
local evidence, raw logs and any personal identifiers out of Git. Do not
merge proposal queues. Convert them into reviewed data corrections/additions
in batches of at most 100 approved entries per country data PR. A long
session can yield several audit packets; review them incrementally rather
than accepting an entire queue without corroboration. Existing `stage`,
`audit`, `export` and `promote` remain available for focused pilots.

## Audit existing inventory (read-only)

Discovery finds additions; this separate opt-in command inspects current seed
URLs for redirect and non-public-service signals. It does not call the local
model, change scheduled validation, apply a replacement, remove any page, send
credentials, or submit forms. Start with a small selection of exact hostnames
whose terms permit the check:

```bash
python -m src.cli.discover_services audit \
  --country ICELAND --limit 25 \
  --target-host starfsmenn.akureyri.is \
  --target-host stimplun.gardabaer.is \
  --target-host innri.reykjavik.is \
  --target-host minarsidur.hafnarfjordur.is \
  --target-host minarsidur.mos.is \
  --target-host minarsidur.reykjavik.is \
  --target-host gamli.akureyri.is \
  --target-host thjonustugatt2.akureyri.is \
  --confirm-target-terms \
  --output .local-discovery/iceland-audit-001.json

python -m src.cli.discover_services report \
  --review .local-discovery/iceland-audit-001.json

python -m src.cli.discover_services export \
  --review .local-discovery/iceland-audit-001.json \
  --output data/discovery/proposals/iceland-audit-001.json
```

The audit selects exact existing URL hostnames, sorts the distinct original URLs,
and inspects up to 100 per run. It reports the inventory, matched, selected,
inspected and skipped URL counts, and the next offset (if more URLs match).
Use the same host scope and seed revision between offset batches to avoid gaps.
Existing noncanonical, query-bearing, insecure or otherwise unsafe URLs are
counted as skipped and never fetched or normalized into an assumed equivalent
URL. Review those manually from the seed. The same robots, timing, HTML-size,
public DNS and exact-host controls used by discovery apply. Redirect codes and
safe chains are retained. For a redirect whose Location contains a query, only
a safe HTTPS hostname hint and a narrow sign-in path indicator are retained;
the query and raw Location are never published or followed. Unapproved redirect
hosts are not contacted.

Audit signals can overlap; counts are not site-type classifications:

- Redirect observed; cross-host redirect; destination already seeded.
- Known authentication-provider redirect (exact hosts only) or explicit login
  path hint; password field or narrow sign-in title observed.
- Possible parked page or staff/intranet title hint.
- HTML fetched, or unavailable/blocked.

HTML fetched does not prove a public government service. A password field or
authentication redirect does not establish that the wider site is login-only.
An indexed page, robots denial, network error or one outage is not conclusive.
Staff-only pages can be publicly reachable without being resident-facing.
A third-party destination can provide a legitimate commissioned public service;
never assume a commercial domain is unrelated.

Publish the sanitized queue as a draft PR using the same Git steps as discovery.
The exported audit kind is deliberately not promotable by the additions command.
A reviewer should inspect the evidence, establish the canonical public entry
point and ownership, and propose a separate reviewed correction or removal PR
with a dated reason and original URL. Preserve useful public guidance before
authentication, retain historical evidence, and do not rewrite a seed to a
commercial/authentication destination just because it responds. Existing
automatic validation and its two-failure policy are unchanged here.

## Reviewed promotion

Preview exact counts without modifying anything:

```bash
python -m src.cli.discover_services promote \
  --review .local-discovery/iceland-002.json
```

After human review, explicitly apply additions on a separate country data branch based on main with the discovery code available:

```bash
python -m src.cli.discover_services promote \
  --review .local-discovery/iceland-002.json --apply
git diff --stat
git diff --check
git diff -- data/toon-seeds/
git status --short
```

Promotion writes only the selected country's existing seed file and its index entry, plus a small machine-readable reviewed evidence record under `data/discovery/reviews/`. Existing pages, historical scan data, unrelated countries and schedules are preserved. No fabricated scan scores are added. Full hostname and URL duplicates are skipped. A genuinely new service path on an existing hostname is appended rather than creating a duplicate domain. The seed and index are recalculated for that country; inspect the diff for unexpected formatting or unrelated index changes. The seed, index and evidence record are separate file writes: use a clean branch and inspect all three before committing.

## Country PR review policy

- At most 100 distinct approved entries (and thus at most 100 new domains), from one existing country, per data PR; stop earlier when worthwhile candidates are exhausted.
- Include only reviewed seed changes, country index counts, reviewed evidence and the AI disclosure in a mergeable data PR. A draft can carry a sanitized pending proposal queue; remove it before merging. The original review file and cache under `.local-discovery/` are ignored, not published.
- Explain the life-event coverage improved, sources and dates, exact added domain and URL counts, exclusions, uncertainty, and model/version.
- Start each batch on the latest main, not on another pending country data PR. Merge after human review and CI, then start the next batch; avoid stacked data PRs and index conflicts.
- Run the existing tests (`python -m pytest tests/ -v`) and lint (`ruff check src/ tests/ scripts/`). Do not change scheduled scan behavior, remove existing domains or create automated PRs in this discovery workflow. The maintainer can explicitly push a draft proposal PR. A temporary outage does not prove a site is retired.

## Building confidence over time

Use small country batches as an evidence-backed improvement to the current imperfect seeds, not as a prerequisite for cleaning the whole inventory. Keep an auditable record of source and observed target, dates, model revision, human decision, operator, priority, jurisdiction and life-event labels. Retest a sample of accepted and rejected candidates from each batch. Do not equate the acceptance rate among reviewed candidates with recall, website usage or accuracy of the entire country corpus.

For accessibility monitoring, prioritize the reviewed essential and important public entry points across life events and levels of government, including multilingual guidance and pages leading into transactions. In an eventual audit of the existing inventory, classify login-only/infrastructure, aliases and unclear ownership separately, verify redirects, and review potential removals in a different PR. Do not automatically delete existing seeds or change the scan schedule here. Service labels and priorities live in the evidence records; the TOON schema is unchanged. Future reporting can group accessibility results by life event, priority and jurisdiction, with coverage denominators and separate reporting for inaccessible/untested steps. No scanner scheduling or accessibility score changes are made in this PR.

Presence of an entry point does not prove usage, accessibility, satisfaction or completion of an end-to-end journey.
