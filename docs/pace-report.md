---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2026-12-04 14:42 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,696 | 100.0% (87,690) | 12,515 (last 7d) | 1,787.9/day | 49.1d | 🟢 Caught up |
| social_media | 30d | 87,696 | 100.0% (87,690) | 11,945 (last 7d) | 1,706.4/day | 51.4d | 🟢 Caught up |
| technology | 30d | 87,696 | 100.0% (87,690) | 11,627 (last 7d) | 1,661.0/day | 52.8d | 🟢 Caught up |
| third_party_js | 30d | 87,696 | 100.0% (87,690) | 11,316 (last 7d) | 1,616.6/day | 54.2d | 🟢 Caught up |
| overlays | 30d | 87,696 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,696 | 13.4% (11,760) | 1,417 (last 7d) | 202.4/day | 433.2d | 🔴 Behind |
| relationships | 60d | 87,696 | 94.7% (83,044) | 10,024 (last 7d) | 1,432.0/day | 61.2d | 🟡 Marginal |
| lighthouse | 60d | 87,696 | 100.0% (87,690) | 10,344 (last 7d) | 1,477.7/day | 59.3d | 🟢 On pace |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
