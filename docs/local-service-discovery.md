---
title: Local public service discovery
layout: page
---

# Local public service discovery

This optional, manually run tool supports [issue #160](https://github.com/mgifford/eu-plus-government-scans/issues/160).
It proposes public service entry points from authoritative government portals, organized by life events. It does not replace existing imports, validate institutional ownership automatically, or run in scheduled scans.

The goal is useful public service coverage, not an exhaustive DNS inventory. Record staff-only and infrastructure candidates in local review files, not active public-service seeds. Keep public authentication dependencies for future journey research; do not promote login-only pages automatically.

## Scope and evidence

Start with Iceland, the Netherlands, France, Canada, Ontario, Catalonia and Scotland; Toronto, Barcelona, Edinburgh and Reykjavík are municipal pilot sources. The [source registry](https://github.com/mgifford/eu-plus-government-scans/blob/main/data/discovery/service_sources.json) explicitly identifies the country and jurisdiction of each source. A source's affiliation is not necessarily the target's affiliation: reviewers must confirm it. Municipal suffix identifiers in this pilot are project-local, not ISO municipality identifiers. Expand the registry with official sources in reviewed PRs; prioritize national and regional capitals, large municipalities and meaningful service responsibilities.

The initial labels are a limited crosswalk inspired by the [OECD life-event framework](https://reforms-investments.ec.europa.eu/document/download/db0fd73b-d198-4784-9647-af7c7b182e85_cs?filename=Day%201%20-%20Insights%20from%20TSI%20project%20on%20user%20satisfaction%20-%20OECD.pdf), the [EU eGovernment Benchmark](https://digital-strategy.ec.europa.eu/en/library/digital-decade-2026-egovernment-benchmark-2026), [Government.nl](https://www.government.nl/themes/life-events) and [GovStack](https://govstack.global/news/the-case-for-international-collaboration-around-the-whole-of-government-approach-to-digital/). Full taxonomy mapping and CPSV-AP export are future work. Frequency, criticality and service usage are not inferred by this tool.

## Local setup

Use the repository's existing Python 3.12 environment and dependencies. Start your local llama.cpp router at `http://127.0.0.1:8080/v1`. Its aliases should include `small` and/or `large`. If authentication is enabled, the CLI reads the key from `~/.config/llama/api-key` or the file selected by `LLAMA_API_KEY_FILE`. It never sends that key to government websites. No cloud fallback exists.

Check the source terms and permitted AI-assisted use before running. The CLI requires explicit confirmation, observes robots.txt, fails closed if robots cannot be read, uses one request per second per approved source hostname or slower, and reads only capped HTML. It does not follow redirects, execute scripts, or fetch external target links automatically. A source returning a redirect or requiring JavaScript may need a different curated URL. DNS is checked for non-public addresses but not pinned; use only trusted source origins, not arbitrary websites.

## One batch at a time

From a clean branch based on current main:

```bash
python -m src.cli.discover_services stage \
  --country ICELAND \
  --model small \
  --model-revision gpt-oss-20b-Q4_K_M \
  --max-pages 20 \
  --limit 25 \
  --output .local-discovery/iceland-001.json \
  --confirm-source-terms
```

The above stages at most 25 distinct hostname candidates. The tool uses a bounded source crawl (depth two, within explicitly curated hostnames), extracts visible link labels and titles, and sends short evidence to the local model. It prioritizes new full hostnames; it does not collapse unrelated subdomains. It considers one URL per hostname per batch. Only HTTPS URLs without query strings are supported in this pilot. This means some valid services will be missed. Source pages are fetched again on a subsequent run; validated non-unknown model suggestions are cached locally using the explicit model revision, prompt version and evidence. No raw HTML is retained. A source observation status distinguishes inaccessible or disallowed sources from successfully collected pages.

Review the local JSON manually. For each candidate:

1. Open the public target and ensure the actual entry point works; verify institutional affiliation or official commissioning, the correct country and administrative level, and the relationship to the life event.
2. Correct jurisdiction, source evidence, site type and life-event labels using public evidence. Do not copy a model's conclusion without verification. Leave ambiguous candidates pending or reject them. Never use private login credentials.
3. For an accepted public service, set `review_status` to `approved`, `verified_public_url` to `true`, and write a specific `review_note` with the verification outcome. Retain the supporting source URL, title, anchor text and an exact evidence excerpt. Do not include personal data or credentials. The review requires one or more valid life-event labels.
4. Approval is manual, not a computed accuracy score. Authentication-only, internal, unrelated and unknown classifications cannot be promoted. For later batches pass the previous reviewed JSON with `--exclude-review` (repeat for more than one file) to skip previously accepted/rejected hostnames.

For regional and municipal sources, use `--jurisdiction CA-ON`, `--jurisdiction ES-CT`, `--jurisdiction GB-SCT`, or a specific municipal source identifier such as `CA-ON:toronto`. All results still belong in the established country TOON file, not a new country file.

Preview the exact promotion counts without modifying anything:

```bash
python -m src.cli.discover_services promote \
  --review .local-discovery/iceland-001.json
```

Then explicitly apply reviewed additions:

```bash
python -m src.cli.discover_services promote \
  --review .local-discovery/iceland-001.json --apply

git diff --stat
git diff --check
git diff -- data/toon-seeds/
git status --short
```

Promotion writes only the selected country's existing seed file and its index entry, plus a small machine-readable reviewed evidence record under `data/discovery/reviews/`. Existing pages, historical scan data, unrelated countries and schedules are preserved. No fabricated scan scores are added. Full hostname and URL duplicates are skipped. A genuinely new service path on an existing hostname is appended rather than creating a duplicate domain. The seed and index are recalculated for that country; inspect the diff for unexpected formatting or unrelated index changes. The seed, index and evidence record are separate file writes: use a clean branch and inspect all three before committing.

## Country PR review policy

- At most 100 distinct approved hostnames, from one existing country, per data PR; stop earlier when the source list or worthwhile candidates are exhausted.
- Include only the reviewed seed changes, country index count changes, and reviewed evidence record. The review file and cache under `.local-discovery/` are ignored, not published.
- Explain the life-event coverage improved, sources and dates, exact added domain and URL counts, exclusions, uncertainty, and model/version. A small valuable batch is better than filling the quota.
- Start each batch on the latest main, not on another pending country data PR. Merge after human review and CI, then start the next batch; avoid stacked data PRs and index conflicts.
- Run the existing tests (`python -m pytest tests/ -v`) and lint (`ruff check src/ tests/ scripts/`). Do not change scheduled scan behavior, remove existing domains or create automated PRs. A temporary outage does not prove a site is retired.

Measure the pilot's precision, model failures, discarded candidates, time and manual review effort before expanding. Presence of an entry point does not prove usage, accessibility, satisfaction or completion of an end-to-end journey.
