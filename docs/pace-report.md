---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2026-12-14 18:47 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,696 | 100.0% (87,690) | 9,139 (last 7d) | 1,305.6/day | 67.2d | 🟢 Caught up |
| social_media | 30d | 87,696 | 100.0% (87,690) | 11,794 (last 7d) | 1,684.9/day | 52.0d | 🟢 Caught up |
| technology | 30d | 87,696 | 100.0% (87,690) | 13,885 (last 7d) | 1,983.6/day | 44.2d | 🟢 Caught up |
| third_party_js | 30d | 87,696 | 100.0% (87,690) | 10,299 (last 7d) | 1,471.3/day | 59.6d | 🟢 Caught up |
| overlays | 30d | 87,696 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,696 | 14.9% (13,091) | 1,331 (last 7d) | 190.1/day | 461.2d | 🔴 Behind |
| relationships | 60d | 87,696 | 95.0% (83,278) | 7,028 (last 7d) | 1,004.0/day | 87.3d | 🔴 Behind |
| lighthouse | 60d | 87,696 | 100.0% (87,690) | 11,248 (last 7d) | 1,606.9/day | 54.6d | 🟢 On pace |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
