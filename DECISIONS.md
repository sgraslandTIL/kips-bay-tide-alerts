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

## Stage 2: test the APIs

| # | Decision | Why | Revisit if |
|---|---|---|---|
| 11 | Observed wind comes from Robbins Reef (8530973), not The Battery. _Proposed, waiting for my call._ | The Battery has no wind sensor (checked its sensor list; every wind request errors). Robbins Reef is the nearest station with wind, about 7 mi SW, in the same upper harbor as The Battery's water-level gauge. The alternative is Kings Point (8516945), about 12 mi NE on Long Island Sound. | Robbins Reef wind goes offline, or Kings Point explains the water-level gap better. |
| 12 | Network: a personal cloud environment, "Tide alerts (NOAA and NWS)", allows only `api.tidesandcurrents.noaa.gov` and `api.weather.gov`. | The default environment blocked both hosts. | — |
| 13 | NOAA can answer HTTP 200 with an `{"error": ...}` body, so the scripts check for it and stop. | This is how the missing Battery wind showed up. A silent empty file would have hidden it. | — |
| 14 | The NWS forecast point is confirmed: Waterside Plaza and the CLAUDE.md point are both in NWS grid cell OKX 34,43. | Checked with `/points` for both coordinates. | — |

### What the raw data looks like (one pull, 2026-12-08)

- **Tide predictions (8518695):** 58 rows over 14 days, each with `t` (local time text, `YYYY-MM-DD HH:MM`), `v` (feet above MLLW, as text), and `type` (`H` or `L`). Heights run from -0.53 to 5.23 ft. NOAA confirms this is a subordinate station of The Battery: highs are 0.95 x the Battery height, 63 min later; lows are 1.09 x, 46 min later.
- **Water level (The Battery):** 240 rows, one every 6 minutes. `v` is the height, `s` is the sigma (spread of the readings), `f` holds four quality flags, and `q` is `p` (preliminary, not yet verified). Three rows have an empty `v` with flags `1,1,1,1`, so staging must handle nulls.
- **Wind (Robbins Reef):** 240 rows, one every 6 minutes. `s` is speed and `g` is gust, both in KNOTS (multiply by 1.15078 for mph). `d` is direction in degrees, `dr` is the compass text, `f` holds flags.
- **NWS hourly forecast:** 156 hourly periods (6.5 days). `startTime` carries its UTC offset (`-05:00`). Every `windSpeed` in this pull is `"N mph"`; the `"10 to 15 mph"` range form did not appear, but the Stage 4 parser must handle both (it shows up in other NWS forecasts). `windDirection` is compass text (this pull shows 7 of the 16 points). `windGust` is always null in the hourly forecast.
- **NOAA flood levels for The Battery:** NWS minor 10.49, moderate 11.74, major 13.24. These look like they're on the station datum (STND), where MLLW is 3.29. If so, minor flooding is about 7.2 ft MLLW. Confirm in Stage 4 before using it.
