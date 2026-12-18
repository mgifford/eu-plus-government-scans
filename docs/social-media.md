---
title: Social Media Scanning
layout: page
---

> **Method change, November 2026.** Until this change, any link whose address
> contained `/@name` was counted as Mastodon. TikTok, YouTube, Threads, Medium
> and Substack use the same pattern, so their links were counted as Mastodon
> too. That overstated Mastodon use and raised Digital Sovereignty Scores.
> Results stored before the change are corrected automatically, and TikTok,
> YouTube, Blacksky and Gander are now tracked as platforms of their own.
> TikTok and YouTube counts stay incomplete until every page has been
> rescanned, because older scans kept only the TikTok and YouTube links that
> used `/@name`.
>
> **Counting change, November 2026.** Figures used to count a page under a
> platform if any scan had ever found a link, so a government that left a
> platform still counted as using it. Each page is now counted as of its most
> recent successful scan. A scan that fails, or returns an error page such as
> a 404, is not treated as the page dropping its links.

<!-- SOCIAL_MEDIA_STATS_START -->

<div id="sm-tier-pie-container" style="float:right;margin:0 0 1rem 1.5rem;width:260px;max-width:45%;">
<svg role="img" aria-labelledby="pie-title pie-desc" viewBox="0 0 240 314" width="240" height="314" xmlns="http://www.w3.org/2000/svg">
<title id="pie-title">Social media tier distribution</title>
<desc id="pie-desc">Pie chart: social media tier distribution across 87,696 scanned pages. Legacy only: 33,200 (37.9%), Modern only: 138 (0.2%), Mixed: 1,158 (1.3%), No Social: 48,166 (54.9%)</desc>
<path d="M 120,110 L 120.000,20.000 A 90,90 0 0,1 172.150,183.351 Z" fill="#1a8cd8" stroke="#fff" stroke-width="1"><title>Twitter/X only: 33,200 (40.2%)</title></path>
<path d="M 120,110 L 172.150,183.351 A 90,90 0 0,1 171.377,183.894 Z" fill="#0085ff" stroke="#fff" stroke-width="1"><title>Modern only: 138 (0.2%)</title></path>
<path d="M 120,110 L 171.377,183.894 A 90,90 0 0,1 164.683,188.125 Z" fill="#7856ff" stroke="#fff" stroke-width="1"><title>Mixed: 1,158 (1.4%)</title></path>
<path d="M 120,110 L 164.683,188.125 A 90,90 0 1,1 120.000,20.000 Z" fill="#cccccc" stroke="#fff" stroke-width="1"><title>No Social: 48,166 (58.3%)</title></path>
<rect x="20" y="216" width="14" height="14" fill="#1a8cd8"/>
<text x="40" y="227" font-size="11" font-family="sans-serif" fill="#333">Twitter/X only (40.2%)</text>
<rect x="20" y="238" width="14" height="14" fill="#0085ff"/>
<text x="40" y="249" font-size="11" font-family="sans-serif" fill="#333">Modern only (0.2%)</text>
<rect x="20" y="260" width="14" height="14" fill="#7856ff"/>
<text x="40" y="271" font-size="11" font-family="sans-serif" fill="#333">Mixed (1.4%)</text>
<rect x="20" y="282" width="14" height="14" fill="#cccccc"/>
<text x="40" y="293" font-size="11" font-family="sans-serif" fill="#333">No Social (58.3%)</text>
</svg>
<p style="text-align:center;font-size:0.75em;margin:0.3rem 0 0;color:#555;font-style:italic;">Social media tier distribution</p>
</div>

_Stats as of 2026-12-18 06:28 UTC — last scan: 2026-12-18_

**502** scan batches run

**87,690** of **87,696** available pages scanned (**100.0%** coverage)
**82,656** of **87,690** scanned pages were reachable (**94.3%**)

**Legacy social media** (older, centralised platforms):

| Platform | Pages with link | % of scanned | % of reachable |
|----------|----------------|:------------:|:--------------:|
| 🐦 Twitter | **13,738** | 15.7% | 16.6% |
| ✖ X | **3,963** | 4.5% | 4.8% |
| 👍 Facebook | **29,831** | 34.0% | 36.1% |
| 💼 LinkedIn | **10,932** | 12.5% | 13.2% |
| TikTok | **1,715** | 2.0% | 2.1% |
| YouTube | **13,681** | 15.6% | 16.6% |

**Modern / open social media** (decentralised or open platforms):

| Platform | Pages with link | % of scanned | % of reachable |
|----------|----------------|:------------:|:--------------:|
| 🦋 Bluesky | **900** | 1.0% | 1.1% |
| Blacksky | **0** | 0.0% | 0.0% |
| Gander | **0** | 0.0% | 0.0% |
| 🐘 Mastodon / Fediverse | **500** | 0.6% | 0.6% |

<div style="clear:both;"></div>

📥 Machine-readable results are available as the [social-media-data.json artifact (machine-readable JSON)](https://github.com/mgifford/eu-plus-government-scans/actions/workflows/generate-scan-progress.yml).

---

## Digital Sovereignty Rankings

Countries ranked by **Digital Sovereignty Score**: the percentage of reachable pages using *no social media* or *modern open platforms only* (Mastodon, Bluesky, Blacksky, Gander).  A higher score means fewer links to centralised corporate social-media platforms (Twitter / X, Facebook, LinkedIn, TikTok, YouTube).  Pages with no social-media links at all score highest; pages linking only to open platforms also rank well.  **Legacy Exposure** shows the percentage of reachable pages that still link to at least one of those corporate platforms.

| Rank | Country | Sovereignty Score | No Social | Modern Only | Legacy Exposure | Tier |
|------|---------|:-----------------:|:---------:|:-----------:|:---------------:|------|
| 1 | Norway | 75.8% | 183 | 2 | 24.2% | 🥉 Growing |
| 2 | Finland | 74.6% | 141 | 0 | 25.4% | 🥉 Growing |
| 3 | Lithuania | 72.8% | 83 | 0 | 27.2% | 🥉 Growing |
| 4 | Malta | 71.8% | 427 | 0 | 28.2% | 🥉 Growing |
| 5 | Iceland | 71.3% | 102 | 0 | 28.7% | 🥉 Growing |
| 6 | France | 66.4% | 6,186 | 13 | 33.6% | 🥉 Growing |
| 7 | Germany | 65.5% | 4,223 | 39 | 34.5% | 🥉 Growing |
| 8 | Portugal | 65.3% | 2,113 | 1 | 34.7% | 🥉 Growing |
| 9 | Canada | 64.2% | 2,748 | 4 | 35.8% | 🥉 Growing |
| 10 | Netherlands | 64.2% | 577 | 10 | 35.8% | 🥉 Growing |
| 11 | Denmark | 63.0% | 951 | 0 | 37.0% | 🥉 Growing |
| 12 | Greece | 62.9% | 1,041 | 1 | 37.1% | 🥉 Growing |
| 13 | Switzerland | 62.7% | 1,299 | 9 | 37.3% | 🥉 Growing |
| 14 | Czechia | 62.3% | 502 | 0 | 37.7% | 🥉 Growing |
| 15 | Slovenia | 62.0% | 129 | 0 | 38.0% | 🥉 Growing |
| 16 | United Kingdom | 62.0% | 11,618 | 7 | 38.0% | 🥉 Growing |
| 17 | Sweden | 61.6% | 1,005 | 1 | 38.4% | 🥉 Growing |
| 18 | Slovakia | 61.0% | 255 | 0 | 39.0% | 🥉 Growing |
| 19 | Romania | 60.8% | 211 | 3 | 39.2% | 🥉 Growing |
| 20 | Belgium | 59.3% | 731 | 4 | 40.7% | 🥉 Growing |
| 21 | Croatia | 58.7% | 149 | 0 | 41.3% | 🥉 Growing |
| 22 | Hungary | 56.5% | 216 | 2 | 43.5% | 🥉 Growing |
| 23 | Bulgaria | 54.1% | 165 | 0 | 45.9% | 🥉 Growing |
| 24 | Spain | 52.7% | 2,948 | 2 | 47.3% | 🥉 Growing |
| 25 | Austria | 51.7% | 408 | 0 | 48.3% | 🥉 Growing |
| 26 | Estonia | 50.3% | 193 | 0 | 49.7% | 🥉 Growing |
| 27 | Poland | 47.9% | 6,641 | 35 | 52.1% | 🥉 Growing |
| 28 | Ireland | 45.7% | 230 | 0 | 54.3% | 🥉 Growing |
| 29 | Luxembourg | 44.6% | 244 | 0 | 55.4% | 🥉 Growing |
| 30 | Italy | 43.7% | 2,144 | 5 | 56.3% | 🥉 Growing |
| 31 | Latvia | 38.5% | 296 | 0 | 61.5% | ⚠️ Legacy-heavy |
| 32 | Cyprus | 24.1% | 7 | 0 | 75.9% | ⚠️ Legacy-heavy |

---

## Social Media Scan by Country

**Available**: all government pages tracked in our domain list. **Reachable**: of those scanned, pages that returned a valid HTTP response (not an error or timeout). **Sov. Score**: Digital Sovereignty Score — % of reachable pages with no social media or modern-only social presence. Tier columns classify each page by its overall social media presence; platform columns count pages with at least one link to that platform, so a page may appear in more than one platform column. Both describe each page as of its most recent successful scan: a page that removed a link no longer counts, and a failed scan leaves the page as it was last seen.

| Country | Scanned | Available | Reachable | Sov. Score | No Social | Legacy-only | Twitter | X | Facebook | LinkedIn | TikTok | YouTube | Modern | Mixed | Bluesky | Blacksky | Gander | Mastodon | Scan Period |
|---------|---------|-----------|-----------|:----------:|-----------|-------------|---------|---|----------|----------|--------|---------|--------|-------|---------|----------|--------|----------|-------------|
| Austria | 822 | 822 | 789 | 51.7% | 408 | 363 | 35 | 24 | 351 | 189 | 19 | 259 | 0 | 18 | 18 | 0 | 0 | 0 | Aug 2026 – Dec 2026 |
| Belgium | 1,329 | 1,329 | 1,240 | 59.3% | 731 | 460 | 158 | 71 | 446 | 321 | 21 | 229 | 4 | 45 | 27 | 0 | 0 | 22 | Aug 2026 – Dec 2026 |
| Bulgaria | 353 | 353 | 305 | 54.1% | 165 | 140 | 22 | 6 | 119 | 14 | 2 | 65 | 0 | 0 | 0 | 0 | 0 | 0 | Aug 2026 – Dec 2026 |
| Canada | 4,469 | 4,469 | 4,288 | 64.2% | 2,748 | 1,488 | 463 | 167 | 1,391 | 616 | 25 | 743 | 4 | 48 | 51 | 0 | 0 | 1 | Aug 2026 – Dec 2026 |
| Croatia | 257 | 257 | 254 | 58.7% | 149 | 105 | 47 | 15 | 98 | 35 | 22 | 69 | 0 | 0 | 0 | 0 | 0 | 0 | Aug 2026 – Dec 2026 |
| Czechia | 866 | 866 | 806 | 62.3% | 502 | 304 | 127 | 32 | 276 | 38 | 0 | 143 | 0 | 0 | 0 | 0 | 0 | 0 | Aug 2026 – Dec 2026 |
| Denmark | 1,536 | 1,536 | 1,509 | 63.0% | 951 | 541 | 157 | 19 | 452 | 324 | 0 | 36 | 0 | 17 | 17 | 0 | 0 | 0 | Aug 2026 – Dec 2026 |
| Estonia | 401 | 401 | 384 | 50.3% | 193 | 191 | 52 | 5 | 183 | 71 | 3 | 113 | 0 | 0 | 0 | 0 | 0 | 0 | Aug 2026 – Dec 2026 |
| Finland | 199 | 199 | 189 | 74.6% | 141 | 47 | 13 | 7 | 34 | 36 | 0 | 29 | 0 | 1 | 1 | 0 | 0 | 0 | Aug 2026 – Dec 2026 |
| France | 10,009 | 10,009 | 9,342 | 66.4% | 6,186 | 2,996 | 1,428 | 637 | 2,709 | 1,740 | 220 | 1,192 | 13 | 147 | 143 | 0 | 0 | 35 | Aug 2026 – Dec 2026 |
| Germany | 6,599 | 6,599 | 6,509 | 65.5% | 4,223 | 1,997 | 1,089 | 203 | 1,634 | 651 | 151 | 1,030 | 39 | 250 | 137 | 0 | 0 | 227 | Aug 2026 – Dec 2026 |
| Greece | 1,752 | 1,752 | 1,657 | 62.9% | 1,041 | 613 | 237 | 70 | 565 | 139 | 15 | 386 | 1 | 2 | 0 | 0 | 0 | 3 | Aug 2026 – Dec 2026 |
| Hungary | 392 | 392 | 386 | 56.5% | 216 | 168 | 29 | 0 | 159 | 15 | 21 | 96 | 2 | 0 | 0 | 0 | 0 | 2 | Aug 2026 – Dec 2026 |
| Iceland | 145 | 145 | 143 | 71.3% | 102 | 41 | 8 | 6 | 41 | 7 | 6 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | Aug 2026 – Dec 2026 |
| Ireland | 536 | 536 | 503 | 45.7% | 230 | 252 | 158 | 42 | 227 | 113 | 20 | 167 | 0 | 21 | 18 | 0 | 0 | 3 | Aug 2026 – Dec 2026 |
| Italy | 5,351 | 5,351 | 4,917 | 43.7% | 2,144 | 2,752 | 2,015 | 154 | 2,565 | 590 | 46 | 1,979 | 5 | 16 | 0 | 0 | 0 | 21 | Aug 2026 – Dec 2026 |
| Latvia | 803 | 803 | 768 | 38.5% | 296 | 461 | 274 | 63 | 449 | 185 | 31 | 307 | 0 | 11 | 5 | 0 | 0 | 6 | Aug 2026 – Dec 2026 |
| Lithuania | 122 | 122 | 114 | 72.8% | 83 | 31 | 2 | 4 | 31 | 20 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 0 | Aug 2026 – Dec 2026 |
| Luxembourg | 573 | 573 | 547 | 44.6% | 244 | 162 | 178 | 12 | 271 | 235 | 14 | 112 | 0 | 141 | 141 | 0 | 0 | 3 | Aug 2026 – Dec 2026 |
| Malta | 610 | 610 | 595 | 71.8% | 427 | 168 | 47 | 15 | 158 | 71 | 10 | 56 | 0 | 0 | 0 | 0 | 0 | 0 | Aug 2026 – Dec 2026 |
| Netherlands | 945 | 945 | 915 | 64.2% | 577 | 261 | 107 | 85 | 284 | 213 | 7 | 161 | 10 | 67 | 49 | 0 | 0 | 33 | Aug 2026 – Dec 2026 |
| Norway | 249 | 249 | 244 | 75.8% | 183 | 59 | 4 | 13 | 35 | 45 | 0 | 16 | 2 | 0 | 0 | 0 | 0 | 2 | Aug 2026 – Dec 2026 |
| Poland | 14,951 | 14,951 | 13,934 | 47.9% | 6,641 | 7,208 | 1,019 | 346 | 7,058 | 840 | 559 | 1,553 | 35 | 50 | 1 | 0 | 0 | 84 | Aug 2026 – Dec 2026 |
| Portugal | 3,508 | 3,508 | 3,238 | 65.3% | 2,113 | 1,118 | 349 | 98 | 1,031 | 269 | 44 | 778 | 1 | 6 | 2 | 0 | 0 | 5 | Aug 2026 – Dec 2026 |
| Cyprus | 29 | 29 | 29 | 24.1% | 7 | 21 | 12 | 1 | 22 | 3 | 0 | 17 | 0 | 1 | 1 | 0 | 0 | 1 | Aug 2026 – Dec 2026 |
| Romania | 807 | 807 | 352 | 60.8% | 211 | 138 | 43 | 8 | 136 | 16 | 5 | 46 | 3 | 0 | 0 | 0 | 0 | 3 | Aug 2026 – Dec 2026 |
| Slovakia | 442 | 442 | 418 | 61.0% | 255 | 162 | 19 | 10 | 155 | 57 | 12 | 73 | 0 | 1 | 1 | 0 | 0 | 0 | Aug 2026 – Dec 2026 |
| Slovenia | 214 | 214 | 208 | 62.0% | 129 | 78 | 25 | 7 | 69 | 13 | 6 | 47 | 0 | 1 | 1 | 0 | 0 | 0 | Aug 2026 – Dec 2026 |
| Spain | 6,091 | 6,091 | 5,598 | 52.7% | 2,948 | 2,562 | 1,682 | 543 | 1,865 | 565 | 177 | 1,693 | 2 | 86 | 78 | 0 | 0 | 10 | Aug 2026 – Dec 2026 |
| Sweden | 1,702 | 1,702 | 1,633 | 61.6% | 1,005 | 609 | 82 | 22 | 507 | 419 | 27 | 214 | 1 | 18 | 18 | 0 | 0 | 1 | Aug 2026 – Dec 2026 |
| Switzerland | 2,123 | 2,123 | 2,085 | 62.7% | 1,299 | 699 | 195 | 235 | 228 | 558 | 12 | 424 | 9 | 78 | 56 | 0 | 0 | 33 | Aug 2026 – Dec 2026 |
| United Kingdom | 19,511 | 19,511 | 18,763 | 62.0% | 11,618 | 7,005 | 3,668 | 1,049 | 6,288 | 2,524 | 240 | 1,618 | 7 | 133 | 135 | 0 | 0 | 5 | Aug 2026 – Dec 2026 |
| **Total** | **87,696** | **87,696** | **82,662** | **58.4%** | **48,166** | **33,200** | **13,744** | **3,969** | **29,837** | **10,932** | **1,715** | **13,687** | **138** | **1,158** | **900** | **0** | **0** | **500** | — |

> Hover or focus any non-zero country-table count to preview matching pages. Activate the number to keep the preview open. Full machine-readable data is available as the [social-media-data.json artifact (machine-readable JSON)](https://github.com/mgifford/eu-plus-government-scans/actions/workflows/generate-scan-progress.yml).

<!-- SOCIAL_MEDIA_STATS_END -->

---

## Overview

The social media scanner fetches each government page and inspects the HTML for
links to known social platforms. Results are stored in the metadata database
and published to this site via the [Scan Progress Report](scan-progress.md).

Scans run **automatically every 8 hours** via GitHub Actions so that the full
set of ~88,000 URLs across 32 countries can be covered gradually without
overloading government servers.

---

## Platforms Tracked

### Legacy Social Media (older, centralised platforms)

| Platform | Domains detected |
|----------|-----------------|
| **Twitter** | `twitter.com` |
| **X** | `x.com` |
| **Facebook** | `facebook.com`, `fb.com` |
| **LinkedIn** | `linkedin.com` |
| **TikTok** | `tiktok.com`, `m.tiktok.com`, `vm.tiktok.com` |
| **YouTube** | `youtube.com`, `m.youtube.com`, `youtu.be` |

### Modern / Open Social Media (decentralised or open platforms)

| Platform | Domains detected |
|----------|-----------------|
| **Bluesky** | `bsky.app`, `bsky.social` |
| **Blacksky** | `blacksky.community` (an AT Protocol app, like Bluesky) |
| **Gander** | `gander.social`, `gandersocial.ca` (a Canadian AT Protocol app) |
| **Mastodon / Fediverse** | 40+ known instances + `/@username` pattern detection |

The `/@username` pattern is only applied to hosts that are not listed above.
Threads, Medium and Substack also use `/@username` addresses but are not
counted as Mastodon. Threads lets some accounts federate with Mastodon, but it
is run by Meta, so it is not treated as an open platform.

---

## Tier Classification

Each scanned page is assigned one of five tiers:

| Tier | Meaning |
|------|---------|
| `unreachable` | Page could not be fetched (network error, timeout, 4xx/5xx) |
| `no_social` | Page is reachable but contains no recognised social media links |
| `twitter_only` | Page links only to legacy platforms (Twitter, X, Facebook, LinkedIn, TikTok or YouTube) |
| `modern_only` | Page links only to modern / open platforms (Bluesky, Blacksky, Gander or Mastodon) |
| `mixed` | Page links to at least one legacy platform **and** at least one modern platform |

---

## Viewing Results

### Scan Progress Report

The **[Scan Progress Report](scan-progress.md)** is regenerated after every
scan and shows per-country breakdowns including:

- Total URLs scanned and reachable count
- Tier distribution (twitter-only / modern / mixed / no-social / unreachable)
- Per-platform link counts (Twitter, X, Bluesky, Mastodon)
- Date range showing when each country was last scanned

### GitHub Actions Artifacts

Each workflow run also uploads a scan artifact containing:

- `data/metadata.db` — the full SQLite results database
- `social-scan-output.txt` — the raw scan log
- `data/toon-seeds/countries/**_social.toon` — annotated TOON files

To download artifacts:

1. Go to [GitHub Actions → Scan Social Media Links](https://github.com/mgifford/eu-plus-government-scans/actions/workflows/scan-social-media.yml)
2. Click on the relevant workflow run
3. Scroll to the **Artifacts** section at the bottom of the run summary page
4. Download `social-scan-<run_number>` to inspect the database or TOON files

---

## Running a Scan Manually

### Via GitHub Actions (recommended)

1. Go to [Actions → Scan Social Media Links](https://github.com/mgifford/eu-plus-government-scans/actions/workflows/scan-social-media.yml)
2. Click **Run workflow**
3. Optionally enter a country code (e.g. `ICELAND`) or leave blank to scan all
4. Optionally adjust the rate limit (default: 1.0 req/sec)

### Via the command line

```bash
# Scan a single country
python3 -m src.cli.scan_social_media --country ICELAND --rate-limit 1.0

# Scan all countries (with a 110-minute runtime cap)
python3 -m src.cli.scan_social_media --all --max-runtime 110 --rate-limit 1.0
```

---

## Output Format

### Annotated TOON file (`*_social.toon`)

Each scanned page entry gains a `social_media` field. A page that could not be
fetched gets a `social_media_error` field holding the error message instead.

```json
{
  "url": "https://example.gov/",
  "is_root_page": true,
  "social_media": {
    "tier": "mixed",
    "twitter": ["https://twitter.com/example_gov"],
    "x": [],
    "bluesky": ["https://bsky.app/profile/example.bsky.social"],
    "mastodon": [],
    "facebook": [],
    "linkedin": [],
    "tiktok": [],
    "youtube": [],
    "blacksky": [],
    "gander": []
  }
}
```

### Database table (`url_social_media_results`)

| Column | Type | Description |
|--------|------|-------------|
| `url` | TEXT | Page URL |
| `country_code` | TEXT | Country identifier (e.g. `ICELAND`) |
| `scan_id` | TEXT | Unique scan run identifier |
| `is_reachable` | INTEGER | 1 = reachable, 0 = not reachable |
| `twitter_links` | TEXT | JSON list of `twitter.com` hrefs found |
| `x_links` | TEXT | JSON list of `x.com` hrefs found |
| `facebook_links` | TEXT | JSON list of `facebook.com` / `fb.com` hrefs found |
| `linkedin_links` | TEXT | JSON list of `linkedin.com` hrefs found |
| `tiktok_links` | TEXT | JSON list of TikTok hrefs found |
| `youtube_links` | TEXT | JSON list of YouTube hrefs found |
| `bluesky_links` | TEXT | JSON list of Bluesky hrefs found |
| `blacksky_links` | TEXT | JSON list of Blacksky hrefs found |
| `gander_links` | TEXT | JSON list of Gander hrefs found |
| `mastodon_links` | TEXT | JSON list of Mastodon hrefs found |
| `social_tier` | TEXT | Tier classification (see above) |
| `scanned_at` | TEXT | ISO-8601 timestamp of scan |

---

## Countries Covered

Scans cover all 27 EU member states plus 5 allied nations:

| Region | Countries |
|--------|----------|
| EU member states | Austria, Belgium, Bulgaria, Croatia, Czechia, Denmark, Estonia, Finland, France, Germany, Greece, Hungary, Ireland, Italy, Latvia, Lithuania, Luxembourg, Malta, Netherlands, Poland, Portugal, Republic of Cyprus, Romania, Slovakia, Slovenia, Spain, Sweden |
| Allied nations | Canada, Iceland, Norway, Switzerland, United Kingdom |

See also the **[Government Domains](domains.md)** page for a full listing of
all domains tracked per country.

---

## Architecture

```mermaid
flowchart TD
    A["scan-social-media.yml\n(GitHub Actions, every 8 hours)"]
    A --> B["scan_social_media.py (CLI)"]
    B --> C["SocialMediaScannerJob.scan_country()"]
    C --> D["SocialMediaScanner.scan_urls_batch()"]
    D --> E["For each URL"]
    E --> F["httpx.get() → HTML content"]
    F --> G["BeautifulSoup → extract href links\nMatch against platform patterns"]
    G --> H["Classify into social_tier"]
    H --> I["Save to url_social_media_results table"]
    I --> J["Write *_social.toon output file"]
```
