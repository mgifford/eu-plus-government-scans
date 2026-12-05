---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2026-12-05 22:42 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,696 | 100.0% (87,690) | 10,822 (last 7d) | 1,546.0/day | 56.7d | 🟢 Caught up |
| social_media | 30d | 87,696 | 100.0% (87,690) | 11,149 (last 7d) | 1,592.7/day | 55.1d | 🟢 Caught up |
| technology | 30d | 87,696 | 100.0% (87,690) | 11,432 (last 7d) | 1,633.1/day | 53.7d | 🟢 Caught up |
| third_party_js | 30d | 87,696 | 100.0% (87,690) | 10,407 (last 7d) | 1,486.7/day | 59.0d | 🟢 Caught up |
| overlays | 30d | 87,696 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,696 | 13.4% (11,760) | 1,417 (last 7d) | 202.4/day | 433.2d | 🔴 Behind |
| relationships | 60d | 87,696 | 94.7% (83,056) | 10,036 (last 7d) | 1,433.7/day | 61.2d | 🟡 Marginal |
| lighthouse | 60d | 87,696 | 100.0% (87,690) | 9,956 (last 7d) | 1,422.3/day | 61.7d | 🟡 Marginal |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
