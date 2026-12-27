---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2026-12-27 19:25 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,696 | 100.0% (87,690) | 18,685 (last 7d) | 2,669.3/day | 32.9d | 🟡 Marginal |
| social_media | 30d | 87,696 | 100.0% (87,690) | 19,935 (last 7d) | 2,847.9/day | 30.8d | 🟡 Marginal |
| technology | 30d | 87,696 | 100.0% (87,690) | 21,578 (last 7d) | 3,082.6/day | 28.4d | 🟢 On pace |
| third_party_js | 30d | 87,696 | 100.0% (87,690) | 15,673 (last 7d) | 2,239.0/day | 39.2d | 🟢 Caught up |
| overlays | 30d | 87,696 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,696 | 18.2% (15,986) | 1,433 (last 7d) | 204.7/day | 428.4d | 🔴 Behind |
| relationships | 60d | 87,696 | 95.0% (83,300) | 18,857 (last 7d) | 2,693.9/day | 32.6d | 🟢 Ahead |
| lighthouse | 60d | 87,696 | 100.0% (87,690) | 24,290 (last 7d) | 3,470.0/day | 25.3d | 🟢 Ahead |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
