---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2026-12-22 20:52 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,696 | 100.0% (87,690) | 15,529 (last 7d) | 2,218.4/day | 39.5d | 🟢 Caught up |
| social_media | 30d | 87,696 | 100.0% (87,690) | 18,410 (last 7d) | 2,630.0/day | 33.3d | 🟡 Marginal |
| technology | 30d | 87,696 | 100.0% (87,690) | 20,929 (last 7d) | 2,989.9/day | 29.3d | 🟢 On pace |
| third_party_js | 30d | 87,696 | 100.0% (87,690) | 16,646 (last 7d) | 2,378.0/day | 36.9d | 🟡 Marginal |
| overlays | 30d | 87,696 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,696 | 16.6% (14,553) | 1,462 (last 7d) | 208.9/day | 419.9d | 🔴 Behind |
| relationships | 60d | 87,696 | 95.0% (83,299) | 16,863 (last 7d) | 2,409.0/day | 36.4d | 🟢 Ahead |
| lighthouse | 60d | 87,696 | 100.0% (87,690) | 25,997 (last 7d) | 3,713.9/day | 23.6d | 🟢 Ahead |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
