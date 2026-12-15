---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2026-12-15 11:33 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,696 | 100.0% (87,690) | 9,175 (last 7d) | 1,310.7/day | 66.9d | 🟢 Caught up |
| social_media | 30d | 87,696 | 100.0% (87,690) | 10,352 (last 7d) | 1,478.9/day | 59.3d | 🟢 Caught up |
| technology | 30d | 87,696 | 100.0% (87,690) | 14,582 (last 7d) | 2,083.1/day | 42.1d | 🟢 Caught up |
| third_party_js | 30d | 87,696 | 100.0% (87,690) | 8,999 (last 7d) | 1,285.6/day | 68.2d | 🟢 Caught up |
| overlays | 30d | 87,696 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,696 | 14.9% (13,091) | 1,331 (last 7d) | 190.1/day | 461.2d | 🔴 Behind |
| relationships | 60d | 87,696 | 95.0% (83,278) | 6,493 (last 7d) | 927.6/day | 94.5d | 🔴 Behind |
| lighthouse | 60d | 87,696 | 100.0% (87,690) | 11,248 (last 7d) | 1,606.9/day | 54.6d | 🟢 On pace |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
