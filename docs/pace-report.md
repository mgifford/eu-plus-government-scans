---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2026-12-19 15:57 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,696 | 100.0% (87,690) | 11,634 (last 7d) | 1,662.0/day | 52.8d | 🟢 Caught up |
| social_media | 30d | 87,696 | 100.0% (87,690) | 14,325 (last 7d) | 2,046.4/day | 42.9d | 🟢 Caught up |
| technology | 30d | 87,696 | 100.0% (87,690) | 17,473 (last 7d) | 2,496.1/day | 35.1d | 🟡 Marginal |
| third_party_js | 30d | 87,696 | 100.0% (87,690) | 12,948 (last 7d) | 1,849.7/day | 47.4d | 🟢 Caught up |
| overlays | 30d | 87,696 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,696 | 16.6% (14,553) | 1,462 (last 7d) | 208.9/day | 419.9d | 🔴 Behind |
| relationships | 60d | 87,696 | 95.0% (83,299) | 9,694 (last 7d) | 1,384.9/day | 63.3d | 🟡 Marginal |
| lighthouse | 60d | 87,696 | 100.0% (87,690) | 18,320 (last 7d) | 2,617.1/day | 33.5d | 🟢 Ahead |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
