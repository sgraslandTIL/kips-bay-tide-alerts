# Build log

What Claude wrote, and whether I kept, changed, or rejected it.

| Date | Stage | What Claude wrote | My call | Notes |
|---|---|---|---|---|
| 2026-12-08 | 1 | `.gitignore`, `requirements.txt`, `.env.example`, `DECISIONS.md`, this log, README stub, `CLAUDE.md` with the TUNE choices filled in | Kept | |
| 2026-12-08 | 2 | `explore/` test scripts (one per source, plus `_common.py`), five raw files, Robbins Reef wind proposal | Kept | Chose Robbins Reef over Kings Point. |
| 2026-12-08 | 3 | `extract.py` (weekly and daily jobs, `pulls.csv` manifest, one retry), stations and windows in `config/settings.yml`, first real pull | Kept | |
| 2026-12-08 | 4 | `config/thresholds.yml`, `sql/macros.sql`, 6 staging models, 2 marts, 7 tests, `transform.py` | Kept | Added ESE and SE to onshore wind; kept 0 ft for the beach. |
| 2026-12-08 | 5 | `alerts.py` (email, sent log, dry run), `alerts.lead_days` in thresholds, daily and weekly workflows | Kept | Added Gmail secrets myself; first real email arrived. |
| 2026-12-08 | 6 | Full README, clean-clone test | _pending_ | |
