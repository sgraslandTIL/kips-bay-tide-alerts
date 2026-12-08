# Kips Bay tide and wind alerts

## What this repo is
A spin-off of my Data Engineering application project (github.com/sgraslandTIL/de-application, Port Boca Grande king tide alerts). Same pipeline pattern, new location: Kips Bay, Manhattan, on the East River.

The pipeline pulls tide predictions and wind data, models them in DuckDB, and flags extreme high and low tides, adjusting for wind. It refreshes on a schedule and sends an alert when a threshold is crossed.

This is new, separate work. Do not copy code from the application repo. Reuse the structure and conventions only.

Built for: anyone around Kips Bay and Waterside Plaza (East River, East 23rd to 34th Streets) who wants a heads-up about the water. I started it for myself at Waterside Plaza, but alerts must make sense to someone with no context: plain language, what's happening, when, and what it means. Two alert types:
- High water: an unusually high tide is coming in, so be aware of it.
- Low tide: a low tide is low enough to uncover the small beach by the esplanade. Every low counts, day or night.

## How to work with me
I work daily in Tableau, Power BI, and Alteryx, and know some Python. I built one pipeline like this with AI help, so I know the shape, but I'm still building confidence with git, the command line, API details, SQL modelling in DuckDB, scheduling, and tests.

- Builder mode: build it, then walk me through the parts an engineer would ask about. Keep a log of what you wrote and what I kept, changed, or rejected (`BUILD_LOG.md`).

Either way:
- Name every design decision out loud (null handling, deduplication key, full rebuild or incremental, units, time zones), and add it to a DECISIONS.md file.
- Work one stage at a time. Confirm a stage is done before starting the next.
- Remind me to commit at natural checkpoints with clear messages.
- End each reply with the next concrete step.

## Data sources
Verify each of these against the live docs before writing code. Don't trust this list blindly.

### Tide predictions
- Station: East 41st Street Pier, NY (NOAA 8518695). This is the closest NOAA tide station to Kips Bay.
- It is a subordinate station. Its predictions are derived from a reference station with time and height offsets, so NOAA gives high and low times only, not a continuous curve. Request `interval=hilo`.
- API: NOAA CO-OPS data API (`https://api.tidesandcurrents.noaa.gov/api/prod/datagetter`), `product=predictions`, `datum=MLLW`, `units=english`, `time_zone=lst_ldt`. No API key needed. Set the `application` parameter to the repo name.

### Observed water level and wind
- Water level station: The Battery, NY (NOAA 8518750). It's the reference station for much of the harbor.
- Wind station: Robbins Reef, NJ (NOAA 8530973), about 7 miles southwest in the upper harbor. The Battery has no wind sensor (found in Stage 2).
- Products: `water_level` (The Battery), `wind` (Robbins Reef). Use these to compare what happened with what was predicted (the gap is the wind and weather effect).
- Note the distance: The Battery is about 4 miles south of Kips Bay. Say so in the README.

### Wind forecast
Default (kept): the National Weather Service API (`https://api.weather.gov`), hourly gridpoint forecast for Kips Bay (about 40.74 N, 73.975 W). No key needed, but it requires a `User-Agent` header with contact details. Wind speed comes back as text, for example "10 to 15 mph", so parsing it is a staging-layer decision.

### Why wind matters here
Sustained east and northeast winds (for example during a nor'easter) push water into the harbor and raise water above the prediction. Strong northwest and west winds push water out and can produce "blowout" low tides well below the prediction. The alert logic must use wind direction, not just speed.

## Refresh schedule
There's a mismatch to resolve before building:
- Tide predictions are astronomical and known years ahead. A weekly pull of the next 14 days is fine.
- Wind forecasts are only useful about 2 to 3 days out. A weekly run would miss most wind-driven extremes.

Plan (kept): a weekly job pulls tide predictions; a daily job pulls the wind forecast and the last day of observed data, and evaluates alerts. Both run on GitHub Actions cron schedules (times in UTC; convert from America/New_York and note it in the workflow file).

## Pipeline layers
Follow the same structure as the application repo.

1. Raw: save every API response exactly as returned, timestamped, under `data/raw/<source>/`. Commit raw files.
2. Staging (SQL in DuckDB): one model per source. Cast types, convert all times to one time zone, standardize units (feet, mph, degrees), parse NWS wind text, deduplicate on a stated key, and handle nulls explicitly.
3. Mart: one table of upcoming high and low tides with the overlapping wind forecast joined on time, plus a flag column and a reason column. A second table compares predicted with observed water level for the past week.
4. Alerts: a Python script that reads the mart and sends an alert only for new flags, so a rerun doesn't resend the same alert.

Rebuild everything after raw from scratch on each run unless there's a stated reason not to.

## Alert rules
Defaults to discuss with me before coding:
- Extreme high: predicted high above a fixed height in feet above MLLW, or above a lower height when the forecast shows sustained east or northeast wind above a speed threshold.
- Extreme low: predicted low below 0 ft MLLW (a negative tide), or below a higher level when the forecast shows sustained northwest or west wind above a speed threshold.
- Look up the NWS coastal flood thresholds for The Battery and use them as the reference for "extreme high," converted to the same datum.
- Keep every threshold in one config file (`config/thresholds.yml`), not in code.

Alerts go to: email, sent from GitHub Actions to a list of recipients. SMTP credentials live in GitHub Actions secrets (and `.env` locally), never in code.

Still open: the low-tide threshold for the beach. That's a "low enough to comb" level, not only an extreme low. Decide it with me before Stage 4.

## Tests
Add tests that run in GitHub Actions before alerts are sent:
- Row counts are above zero for each staging table.
- No duplicate keys in staging and mart.
- No nulls in time, height, or flag columns.
- Times fall inside the requested window.
- Wind text parsing handles every format seen in raw data.

## Rules
Flag it immediately if any of these is at risk:
- No API keys, tokens, webhook URLs, or passwords in code or commit history. Secrets live in `.env` locally and in GitHub Actions secrets in CI. `.env` and the built `.duckdb` file are in `.gitignore` from the first commit.
- Everything after raw runs from a clean clone with no credentials.
- SQL, Python, or shell only.
- Respect NOAA and NWS usage: one request per need, no tight loops, a descriptive `User-Agent` and `application` value.
- Public data only. Both sources are US government data with no publishing restrictions; confirm this and state it in the README.

## Stages
1. Set up: public repo, virtual environment, DuckDB, `.gitignore`, first commit.
2. Test the APIs: one short script per source, save one raw response each, inspect the shape with me before building more.
3. Extract: scripts that write timestamped raw files.
4. Shape: staging and mart models in SQL, plus tests.
5. Alerts and schedule: alert script, then GitHub Actions workflows.
6. Write it up: README with What I built and who for; The data; How it works; How to run it; What I would do next; Where AI helped. Then test from a clean clone in a different folder.

Stage 1 is built. Continue one stage at a time.
