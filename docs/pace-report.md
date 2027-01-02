---
title: Scanner Cycle Pace Report
layout: page
---

_Generated: 2027-01-02 04:03 UTC_

Whether each scanner is on pace to complete its target cycle (30 days for most
covered in the last 7 days projected forward against the full eligible corpus.
For Relationships, coverage means a successful source-page scan; failed attempts
do not count toward relationship coverage. See
[WORKFLOW_ORCHESTRATION_AUDIT.md](https://github.com/mgifford/eu-plus-government-scans/blob/main/WORKFLOW_ORCHESTRATION_AUDIT.md)
Section 11 for the methodology.

| Scanner | Target cycle | Eligible URLs | Corpus covered | Covered (window) | Daily throughput | Projected cycle | Status |
|---|---|---|---|---|---|---|---|
| accessibility | 30d | 87,764 | 99.9% (87,690) | 16,340 (last 7d) | 2,334.3/day | 37.6d | 🟡 Marginal |
| social_media | 30d | 87,764 | 99.9% (87,710) | 15,169 (last 7d) | 2,167.0/day | 40.5d | 🟢 Caught up |
| technology | 30d | 87,764 | 100.0% (87,726) | 19,845 (last 7d) | 2,835.0/day | 31.0d | 🟡 Marginal |
| third_party_js | 30d | 87,764 | 99.9% (87,690) | 15,349 (last 7d) | 2,192.7/day | 40.0d | 🟢 Caught up |
| overlays | 30d | 87,764 | 1.7% (1,523) | 0 (last 7d) | 0.0/day | —d | ⚪ No data |
| preferences | 90d | 87,764 | 19.0% (16,710) | 724 (last 7d) | 103.4/day | 848.5d | 🔴 Behind |
| relationships | 60d | 87,764 | 95.1% (83,457) | 15,148 (last 7d) | 2,164.0/day | 40.6d | 🟢 Ahead |
| lighthouse | 60d | 87,764 | 100.0% (87,783) | 17,995 (last 7d) | 2,570.7/day | 34.1d | 🟢 Ahead |

_Projection method: `effective daily throughput = distinct URLs covered in the last 7 days ÷ 7`;
`projected cycle days = eligible URLs ÷ effective daily throughput`. The 7-day measurement
window reflects recent scan velocity and is independent of each scanner's own target cycle
length. Relationships measures successful source-page coverage using
`relationship_scan_state.last_successful_at`; other scanners use their configured scan
timestamp. See src/services/cycle_pace_tracker.py's module docstring for why. 'No data' means
the scanner has no rows in its metadata.db within the window (never run against this database,
or the database doesn't cover this scanner)._
