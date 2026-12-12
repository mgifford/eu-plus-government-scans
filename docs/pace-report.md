---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2026-12-12 15:18 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,696 | 100.0% (87,690) | 9,884 (last 7d) | 1,412.0/day | 62.1d | 🟢 Caught up |
| social_media | 30d | 87,696 | 100.0% (87,690) | 12,138 (last 7d) | 1,734.0/day | 50.6d | 🟢 Caught up |
| technology | 30d | 87,696 | 100.0% (87,690) | 13,678 (last 7d) | 1,954.0/day | 44.9d | 🟢 Caught up |
| third_party_js | 30d | 87,696 | 100.0% (87,690) | 12,645 (last 7d) | 1,806.4/day | 48.5d | 🟢 Caught up |
| overlays | 30d | 87,696 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,696 | 14.9% (13,091) | 1,331 (last 7d) | 190.1/day | 461.2d | 🔴 Behind |
| relationships | 60d | 87,696 | 94.9% (83,239) | 7,941 (last 7d) | 1,134.4/day | 77.3d | 🟡 Marginal |
| lighthouse | 60d | 87,696 | 100.0% (87,690) | 5,273 (last 7d) | 753.3/day | 116.4d | 🟢 Caught up |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
