---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2026-12-08 11:50 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,696 | 100.0% (87,690) | 10,115 (last 7d) | 1,445.0/day | 60.7d | 🟢 Caught up |
| social_media | 30d | 87,696 | 100.0% (87,690) | 12,034 (last 7d) | 1,719.1/day | 51.0d | 🟢 Caught up |
| technology | 30d | 87,696 | 100.0% (87,690) | 11,489 (last 7d) | 1,641.3/day | 53.4d | 🟢 Caught up |
| third_party_js | 30d | 87,696 | 100.0% (87,690) | 11,691 (last 7d) | 1,670.1/day | 52.5d | 🟢 Caught up |
| overlays | 30d | 87,696 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,696 | 13.4% (11,760) | 1,417 (last 7d) | 202.4/day | 433.2d | 🔴 Behind |
| relationships | 60d | 87,696 | 94.8% (83,179) | 8,206 (last 7d) | 1,172.3/day | 74.8d | 🟡 Marginal |
| lighthouse | 60d | 87,696 | 100.0% (87,690) | 5,554 (last 7d) | 793.4/day | 110.5d | 🟢 Caught up |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
