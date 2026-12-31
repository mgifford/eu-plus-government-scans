---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2026-12-31 10:59 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,696 | 100.0% (87,690) | 18,539 (last 7d) | 2,648.4/day | 33.1d | 🟡 Marginal |
| social_media | 30d | 87,696 | 100.0% (87,690) | 17,849 (last 7d) | 2,549.9/day | 34.4d | 🟡 Marginal |
| technology | 30d | 87,696 | 100.0% (87,690) | 21,669 (last 7d) | 3,095.6/day | 28.3d | 🟢 On pace |
| third_party_js | 30d | 87,696 | 100.0% (87,690) | 15,432 (last 7d) | 2,204.6/day | 39.8d | 🟢 Caught up |
| overlays | 30d | 87,696 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,696 | 18.2% (15,986) | 1,433 (last 7d) | 204.7/day | 428.4d | 🔴 Behind |
| relationships | 60d | 87,696 | 95.0% (83,313) | 16,972 (last 7d) | 2,424.6/day | 36.2d | 🟢 Ahead |
| lighthouse | 60d | 87,696 | 100.0% (87,690) | 22,244 (last 7d) | 3,177.7/day | 27.6d | 🟢 Ahead |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
