---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2026-12-30 20:02 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,696 | 100.0% (87,690) | 18,484 (last 7d) | 2,640.6/day | 33.2d | 🟡 Marginal |
| social_media | 30d | 87,696 | 100.0% (87,690) | 17,713 (last 7d) | 2,530.4/day | 34.7d | 🟡 Marginal |
| technology | 30d | 87,696 | 100.0% (87,690) | 21,847 (last 7d) | 3,121.0/day | 28.1d | 🟢 On pace |
| third_party_js | 30d | 87,696 | 100.0% (87,690) | 14,962 (last 7d) | 2,137.4/day | 41.0d | 🟢 Caught up |
| overlays | 30d | 87,696 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,696 | 18.2% (15,986) | 1,433 (last 7d) | 204.7/day | 428.4d | 🔴 Behind |
| relationships | 60d | 87,696 | 95.0% (83,313) | 17,570 (last 7d) | 2,510.0/day | 34.9d | 🟢 Ahead |
| lighthouse | 60d | 87,696 | 100.0% (87,690) | 23,435 (last 7d) | 3,347.9/day | 26.2d | 🟢 Ahead |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
