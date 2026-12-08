# Decisions

Each design decision, why it was made, and what would change it. Newest at the bottom.

## Stage 1: set up

| # | Decision | Why | Revisit if |
|---|---|---|---|
| 1 | Audience is me, at Waterside Plaza. There are two alert types: unusually high water, and a low tide low enough to uncover the beach. | The thresholds and wording follow from what I'd do differently. | Someone else starts using it. |
| 2 | Alerts go by email, sent from GitHub Actions. | That's where I'll see them. | Email setup gets too fiddly, in which case use a GitHub issue (no secrets needed). |
| 3 | Wind forecast comes from the NWS hourly gridpoint forecast. Tide schedule: weekly tide pull, daily wind and observed pull. | These are the defaults from CLAUDE.md, kept. Wind forecasts are only useful 2 to 3 days out. | — |
| 4 | Python 3.13 in a `.venv` virtual environment. Dependencies are pinned in `requirements.txt` (duckdb, requests, PyYAML). | Pinned versions give the same result on my laptop and in GitHub Actions. | A dependency needs a security update. |
| 5 | Secrets live in `.env` (gitignored) and in GitHub Actions secrets. `.env.example` lists the names with no values. | No secrets in code or history. | — |
| 6 | The `.duckdb` file is gitignored and rebuilt from `data/raw/` on every run. | Raw files are the source of truth, so a full rebuild is cheap at this size. | Raw history grows large enough that a rebuild is slow. |
| 7 | Location is Waterside Plaza, about 40.737 N, 73.973 W. The forecast point from CLAUDE.md (40.74 N, 73.975 W) is about 300 m away. | I'll confirm in Stage 2 whether both points fall in the same NWS grid cell (about 2.5 km). | They resolve to different grid cells. |
| 8 | I create the GitHub repo myself, as public. | Claude's session isn't allowed to create repos in my account. CLAUDE.md asks for a public repo. | — |
| 9 | DuckDB 2.0: read results with `.fetchall()`. `fetchone()` on a relation was removed, and `con.execute(...).fetchone()` leaves an unfinished result that blocks the connection. | Found while testing setup. Older tutorials, and my application repo, use the old forms. | — |
| 10 | The contact for API requests is the repo URL, kept in `config/settings.yml`, not `.env`. | It's public, not a secret. Keeping it in config means a clean clone runs with no `.env` at all. | NWS asks for an email instead. |
