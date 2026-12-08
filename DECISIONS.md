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
| 11 | Observed wind comes from Robbins Reef (8530973), not The Battery. Accepted. | The Battery has no wind sensor (checked its sensor list; every wind request errors). Robbins Reef is the nearest station with wind, about 7 mi SW, in the same upper harbor as The Battery's water-level gauge. The alternative is Kings Point (8516945), about 12 mi NE on Long Island Sound. | Robbins Reef wind goes offline, or Kings Point explains the water-level gap better. |
| 12 | Network: a personal cloud environment, "Tide alerts (NOAA and NWS)", allows only `api.tidesandcurrents.noaa.gov` and `api.weather.gov`. | The default environment blocked both hosts. | — |
| 13 | NOAA can answer HTTP 200 with an `{"error": ...}` body, so the scripts check for it and stop. | This is how the missing Battery wind showed up. A silent empty file would have hidden it. | — |
| 14 | The NWS forecast point is confirmed: Waterside Plaza and the CLAUDE.md point are both in NWS grid cell OKX 34,43. | Checked with `/points` for both coordinates. | — |

### What the raw data looks like (one pull, 2026-12-08)

- **Tide predictions (8518695):** 58 rows over 14 days, each with `t` (local time text, `YYYY-MM-DD HH:MM`), `v` (feet above MLLW, as text), and `type` (`H` or `L`). Heights run from -0.53 to 5.23 ft. NOAA confirms this is a subordinate station of The Battery: highs are 0.95 x the Battery height, 63 min later; lows are 1.09 x, 46 min later.
- **Water level (The Battery):** 240 rows, one every 6 minutes. `v` is the height, `s` is the sigma (spread of the readings), `f` holds four quality flags, and `q` is `p` (preliminary, not yet verified). Three rows have an empty `v` with flags `1,1,1,1`, so staging must handle nulls.
- **Wind (Robbins Reef):** 240 rows, one every 6 minutes. `s` is speed and `g` is gust, both in KNOTS (multiply by 1.15078 for mph). `d` is direction in degrees, `dr` is the compass text, `f` holds flags.
- **NWS hourly forecast:** 156 hourly periods (6.5 days). `startTime` carries its UTC offset (`-05:00`). Every `windSpeed` in this pull is `"N mph"`; the `"10 to 15 mph"` range form did not appear, but the Stage 4 parser must handle both (it shows up in other NWS forecasts). `windDirection` is compass text (this pull shows 7 of the 16 points). `windGust` is always null in the hourly forecast.
- **NOAA flood levels for The Battery:** NWS minor 10.49, moderate 11.74, major 13.24. These look like they're on the station datum (STND), where MLLW is 3.29. If so, minor flooding is about 7.2 ft MLLW. Confirm in Stage 4 before using it.

## Stage 3: extract

| # | Decision | Why | Revisit if |
|---|---|---|---|
| 15 | NOAA requests ask for times in GMT (UTC), not `lst_ldt` as CLAUDE.md said. Staging converts to New York time. | Local time repeats an hour each November when the clocks go back, so 6-minute readings in that hour would be ambiguous. UTC never repeats. | — |
| 16 | `extract.py` has two jobs. `weekly` pulls 14 days of high/low predictions for East 41st Street. `daily` pulls the NWS forecast plus 48 hours of Battery water level, Battery 6-minute predictions, and Robbins Reef wind. | Matches the schedule in CLAUDE.md. The predictions are fixed, but the forecast and observations change daily. | — |
| 17 | The daily job looks back 48 hours, not 24. | Each day's pull overlaps the previous one, so one failed run leaves no gap. Staging removes the overlap by deduplicating. | Pulls get too large (they're about 40 KB each). |
| 18 | The daily job also pulls The Battery's own predictions, every 6 minutes. | "Predicted vs observed" must compare the same station. East 41st Street predictions are for a different place and are highs and lows only. | — |
| 19 | Every pull adds a row to `data/raw/pulls.csv`: pull time, source, station, file, requested window (UTC), and URL. | Raw files stay byte-for-byte, but staging still knows what was asked for, so it can test that every row is inside the window. | — |
| 20 | Run times are rounded down to a 6-minute mark. | NOAA's 6-minute data sits on :00, :06, :12 and so on. Without rounding, a window starting at 20:01 got a 20:00 reading back, just outside the window. | — |
| 21 | Each request is retried once, after 5 seconds, only for temporary failures (5xx, timeout, dropped connection). If any pull fails, the others still run, and the script then exits non-zero. | NWS returns occasional 500s. A failed run must show as failed in GitHub Actions, not pass silently. | Failures become common. |
| 22 | The NWS `/points` lookup runs on every daily pull (one extra request a day), and is saved. | NWS can remap grid cells, and the saved response records which cell each forecast came from. | — |
| 23 | The Stage 2 test pulls moved to `explore/samples/`. | They were requested in local time, so mixing them with UTC pulls in `data/raw/` would confuse staging. | — |

## Audience change (after Stage 3)

| # | Decision | Why | Revisit if |
|---|---|---|---|
| 24 | The audience widens from me to anyone around Kips Bay. Messages are self-explanatory, and email goes to a list of recipients. | I want it to be convenient for many people, not only me. Replaces decision 1. | — |
| 25 | Low-tide alerts cover every low, day or night. | People use the beach at all hours. | — |

## Stage 4: shape

| # | Decision | Why | Revisit if |
|---|---|---|---|
| 26 | NOAA flood levels for The Battery use the station datum (STND), not MLLW. NWS minor flooding = 10.49 - 3.29 = **7.20 ft MLLW**. | The docs don't say, and the API ignores a datum setting. NOAA's own minor-flood formula (MHHW + 0.04 x range + 1.7 ft) gives 6.95 ft MLLW, which is 10.24 ft on the station datum. That matches the listed 10.19. | NOAA documents the datum. |
| 27 | The high-water threshold is 6.8 ft at East 41st Street: The Battery's 7.20 ft x the 0.95 high-tide ratio. | The predictions are for East 41st Street, and NOAA scales Battery highs by 0.95 to get them. | We find a local flood reference for Kips Bay. |
| 28 | Every threshold lives in `config/thresholds.yml`. `transform.py` flattens it into a one-row `thresholds` table (`high: extreme_ft` becomes `high_extreme_ft`). | No numbers in code. Change the YAML and rerun. | — |
| 29 | The beach (0.0 ft) and wind-adjusted thresholds (5.3 ft high, 0.5 ft low, 20 mph, 6 of 12 hours) are placeholders. | There's no local data on the beach yet. | Real observations come in. |
| 30 | All times are stored in UTC (`time_utc`) and are also shown in New York time (`time_local`). Keys always use UTC. | When the clocks go back, two different UTC times both show as 1:30 AM local. Checked in DuckDB. | — |
| 31 | Dedup keys: `(station, time_utc)` for NOAA tables; `hour_start_utc` for the forecast; the most recent pull wins. | Overlapping pulls repeat the same readings. The newest observation may be verified, and the newest forecast is the most accurate. | — |
| 32 | Nulls: missing observed water level or wind readings are dropped in staging. Predictions and forecast nulls are kept, so the tests fail loudly. | A sensor gap is normal and says nothing about the water. A missing prediction is a real problem. | — |
| 33 | Forecast wind speed: "10 to 15 mph" is parsed into a low (10) and a high (15). The rules use the high, so they err toward warning. | Missing a real event is worse than an extra heads-up. | Too many false alarms. |
| 34 | "Upcoming" and "past 7 days" are measured from the latest pull time, not the clock. | Rebuilding from the same raw files always gives the same tables, which makes testing possible. | — |
| 35 | Each test is a SQL query that returns the rows that break a rule. `transform.py` fails if any test returns rows. Checked by breaking a copy of the database five ways; all five were caught. | Tests are easy to read and add: one file per rule. | — |
| 36 | Heights in alert reasons show two decimals. | One decimal showed -0.013 ft as "-0.0 ft". | — |
| 37 | Onshore wind now includes ESE and SE, as well as NNE to E. The beach threshold stays at 0 ft. | The first data showed about +2 ft for 12 hours (Dec 6-7) as the wind swung E, ESE, SE, SSE, then S. **Correction:** I first described the peak as an ESE wind, but that was a daily average. Hour by hour, the peak (+2.28 ft) came with S wind, which isn't counted yet. | Observed gaps show SE wind doesn't raise water here. |

## Stage 5: alerts and schedule

| # | Decision | Why | Revisit if |
|---|---|---|---|
| 38 | Alert key: flag + tide time in UTC (for example `low_tide|2026-12-22T18:39Z`). Sent keys go in `data/alerts/sent.csv`, which the workflow commits back to the repo. | A rerun, or the next day's run, skips anything already sent. If wind later turns a quiet tide into a high-water tide, that's a new key, so it does get sent. | — |
| 39 | Keys are recorded only after the email is sent. | A failed send is retried the next day. The trade-off: if the send works but the commit fails, the alert is sent twice. A duplicate is better than a missed alert. | — |
| 40 | Alerts go out once a tide is 3 days away or closer (`alerts.lead_days`). | Enough notice to plan, and within the forecast range, so wind-adjusted flags can still trigger. | People want more notice for beach lows. |
| 41 | One email per run lists every new alert, with recipients in Bcc. | Fewer emails, and people on the list don't see each other's addresses. | — |
| 42 | If no SMTP settings exist, `alerts.py` prints the email and records nothing. | Everything after raw runs from a clean clone with no credentials. | — |
| 43 | Schedule (UTC): daily at 11:23 (6:23 AM EST / 7:23 AM EDT); weekly on Mondays at 10:47, before the daily run. Both share a concurrency group, so they never commit at the same time. | GitHub cron is UTC-only. Odd minutes avoid GitHub's on-the-hour delays. | — |
| 44 | The commit step runs even if a later step fails. | Raw files already pulled are kept. Alerts still only send when every test passes. | — |
| 45 | Recipient addresses (`ALERT_TO`) are a secret, not config. | The repo is public; subscribers' email addresses shouldn't be. | — |

## Stage 6: write-up

| # | Decision | Why | Revisit if |
|---|---|---|---|
| 46 | The data is public domain, confirmed on the agencies' own pages. NOAA CO-OPS asks for attribution; NWS asks that you don't claim the data, imply endorsement, or present modified data as official. The README and alert email credit both and say this isn't an official warning. | CLAUDE.md asks to confirm before publishing. | — |
| 47 | The session environment also allows `www.weather.gov` and `tidesandcurrents.noaa.gov`, to read those policy pages. | They're the agencies' websites, not the APIs. | — |
| 48 | SSE and S are not added to the onshore wind list yet. | Two days of data is too little to change a rule on. | A few weeks of `mart_water_level_check` show S wind raising water here. |
