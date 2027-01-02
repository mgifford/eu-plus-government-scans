---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2027-01-02 07:58 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,764 | 99.9% (87,690) | 15,002 (last 7d) | 2,143.1/day | 41.0d | 🟢 Caught up |
| social_media | 30d | 87,764 | 99.9% (87,710) | 15,013 (last 7d) | 2,144.7/day | 40.9d | 🟢 Caught up |
| technology | 30d | 87,764 | 100.0% (87,726) | 19,555 (last 7d) | 2,793.6/day | 31.4d | 🟡 Marginal |
| third_party_js | 30d | 87,764 | 99.9% (87,690) | 14,492 (last 7d) | 2,070.3/day | 42.4d | 🟢 Caught up |
| overlays | 30d | 87,764 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,764 | 19.0% (16,710) | 724 (last 7d) | 103.4/day | 848.5d | 🔴 Behind |
| relationships | 60d | 87,764 | 95.1% (83,457) | 15,161 (last 7d) | 2,165.9/day | 40.5d | 🟢 Ahead |
| lighthouse | 60d | 87,764 | 100.0% (87,783) | 17,571 (last 7d) | 2,510.1/day | 35.0d | 🟢 Ahead |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
