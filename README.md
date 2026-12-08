# Kips Bay tide and wind alerts

## What I built and who for

I live at Waterside Plaza, on the East River in Kips Bay, Manhattan. I wanted two kinds of heads-up about the water outside: when an unusually high tide is coming in, and when a low tide is low enough to uncover the small beach I like to comb. I built it for myself first, but anyone nearby can use it, so the alerts are written for someone with no context.

Every morning a scheduled job checks the next three days of tides against the wind forecast and emails anyone on the list about tides worth knowing about. It sends each alert once.

Wind is the reason this needs more than a tide table. East and southeast wind pushes water into the harbor, and west and northwest wind pushes it out. In this project's first two days of data, the water at The Battery ran 2.3 ft above the prediction on a south wind, then dropped to 0.9 ft below it twelve hours later when the wind swung northwest at over 30 mph.

This is a heads-up, not a flood warning. For official warnings, see the [National Weather Service in New York](https://www.weather.gov/okx).

### What people receive

Here's the first alert it sent, on December 8, 2026:

> **Kips Bay tide alerts: 2 tides to know about, starting Wednesday, December 9 at 3:25 PM**
>
> Upcoming tides on the East River at Kips Bay and Waterside Plaza:
>
> \* Wednesday, December 9 at 3:25 PM: low tide, beach likely uncovered
> Predicted low tide of -0.05 ft is below 0.0 ft, low enough to uncover the beach.
>
> \* Thursday, December 10 at 4:04 PM: low tide, beach likely uncovered
> Predicted low tide of -0.01 ft is below 0.0 ft, low enough to uncover the beach.

The email ends with a note on what the heights mean, where the data comes from, and a link back here.

## The data

Three US government sources, none of which need an API key:

| What | Where | Source |
|---|---|---|
| High and low tide predictions | East 41st Street Pier (NOAA 8518695), the closest tide station to Kips Bay | [NOAA CO-OPS data API](https://api.tidesandcurrents.noaa.gov/api/prod/) |
| Observed water level, and its 6-minute predictions | The Battery (NOAA 8518750), about 4 miles south | NOAA CO-OPS data API |
| Observed wind | Robbins Reef (NOAA 8530973), about 7 miles southwest in the upper harbor | NOAA CO-OPS data API |
| Hourly wind forecast | NWS grid cell OKX 34,43, which covers Waterside Plaza | [National Weather Service API](https://www.weather.gov/documentation/services-web-api) |

A few things about the data shaped the pipeline:

- **East 41st Street is a subordinate station.** NOAA derives its tides from The Battery (highs are 0.95 times as high and 63 minutes later), so it only has high and low times, not a continuous curve.
- **The Battery has no wind sensor,** despite being the main harbor station. I found that when the wind request kept coming back empty, so observed wind comes from Robbins Reef instead.
- **The observed stations aren't in Kips Bay.** The Battery is 4 miles away and Robbins Reef is 7. They show what the harbor is doing, not exactly what's happening at the esplanade.
- **NOAA's flood levels don't say which datum they use.** I worked it out from NOAA's own minor-flood formula: they're on the station datum, so minor flooding at The Battery starts at 7.2 ft above MLLW (Mean Lower Low Water, the average of the lowest daily tides).
- **NWS wind speed is text,** like "10 mph" or "10 to 15 mph", so it's parsed in SQL.
- **NOAA can return an error inside a normal-looking response,** so the extract script checks every response body, not just the status code.

Both agencies publish this data into the public domain. NOAA's [disclaimer](https://tidesandcurrents.noaa.gov/disclaimers.html) asks for attribution, and the NWS [disclaimer](https://www.weather.gov/disclaimer) asks that you don't imply endorsement or present modified data as official. This project credits both and isn't affiliated with either.

## How it works

```
NOAA + NWS APIs -> data/raw/ -> DuckDB staging -> marts -> tests -> email
                  extract.py    |------------ transform.py ------|  alerts.py
```

1. **`extract.py`** saves every API response exactly as returned, under `data/raw/<source>/`, with the pull time in the file name. It also logs each pull in `data/raw/pulls.csv`: the station, file, the time window asked for, and the URL. The weekly job pulls 14 days of tide predictions. The daily job pulls the wind forecast and the last 48 hours of observations, which overlap the day before so one failed run leaves no gap.
2. **`transform.py`** rebuilds a DuckDB database from the raw files on every run, then runs the tests. It needs no network and no credentials.
3. **`alerts.py`** emails tides flagged in the next three days that haven't been sent yet, then records them in `data/alerts/sent.csv`.
4. **GitHub Actions** runs it all: the weekly job on Mondays, and the daily job every morning at 6:23 AM New York time (7:23 AM in summer). Both commit their raw files back to the repo.

### The tables

| Layer | Table | What it holds |
|---|---|---|
| Staging | `stg_pulls` | One row per API pull, from `pulls.csv`. |
| Staging | `stg_tide_predictions` | High and low tides at East 41st Street. |
| Staging | `stg_battery_predictions` | The Battery's predictions every 6 minutes. |
| Staging | `stg_water_level` | Observed water level at The Battery. Missing readings are dropped. |
| Staging | `stg_wind_observed` | Observed wind at Robbins Reef, converted from knots to mph. |
| Staging | `stg_wind_forecast` | NWS hourly forecast, with wind speed parsed from text. |
| Mart | `mart_tide_alerts` | Each upcoming tide, the forecast wind in the 12 hours before it, a flag, and a plain-language reason. |
| Mart | `mart_water_level_check` | Predicted vs observed water at The Battery for the past week, with the gap and the wind. |

Times are stored in UTC and also shown in New York time. Keys always use UTC, because when the clocks go back in November, two different readings both show as 1:30 AM.

### The alert rules

All thresholds are in [`config/thresholds.yml`](config/thresholds.yml).

- **High water:** a predicted high above 6.8 ft, which is The Battery's minor-flood level scaled to East 41st Street. Or above 5.3 ft when at least 6 of the 12 hours before it are forecast to have northeast-to-southeast wind of 20 mph or more.
- **Low tide:** a predicted low below 0 ft, day or night. Or below 0.5 ft when at least 6 of the 12 hours before it are forecast to have west-to-northwest wind of 20 mph or more.

The wind rules use the top of any forecast range, so they err toward warning. Apart from the 6.8 ft flood level, the numbers are starting points, to be tuned against what actually happens.

### Tests

Each test is a SQL file in [`sql/tests/`](sql/tests/) that returns the rows breaking a rule, and `transform.py` fails if any returns a row. In the daily job, alerts only go out if every test passes. The tests check that:

- every staging table has rows
- there are no duplicate keys in staging or the marts
- there are no nulls in time, height, or flag columns
- every row falls inside the time window its pull asked for
- the wind text parser handles known formats and every value in the raw data
- every raw file is in `pulls.csv`
- flags only take known values

To check the tests could actually fail, I broke a copy of the database five ways. They caught all five.

## How to run it

You need Python 3.13 and git.

```bash
git clone https://github.com/sgraslandTIL/kips-bay-tide-alerts.git
cd kips-bay-tide-alerts
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Build the database from the raw files already in the repo and run the tests. This needs no network or credentials:

```bash
python transform.py
```

See what the next alert email would say, without sending it. If everything flagged has already been sent, it says so:

```bash
python alerts.py --dry-run
```

Pull fresh data (this calls NOAA and NWS):

```bash
python extract.py weekly
python extract.py daily
```

To send real email locally, copy `.env.example` to `.env` and fill it in. In GitHub Actions, the same names are repository secrets under **Settings > Secrets and variables > Actions**.

## What I would do next

- **Find out when the beach actually appears.** The 0 ft line is a guess. Logging a few beach days against observed water level would give a real number.
- **Tune the wind rules with real data.** After a season of `mart_water_level_check`, I can see which wind directions and speeds actually move the water here, instead of relying on general rules.
- **Add the current gap to upcoming tides.** If the water is already running 1.5 ft high this morning, the next high tide likely will be too.
- **Use NOAA's own water level forecast** for The Battery, which builds in storm surge, as a second opinion on high water.
- **Let people sign up themselves** instead of me managing the email list.
- **Send a follow-up** when a flag goes away because the wind forecast changed.

## Where AI helped

I built this with Claude, an AI assistant, in what I called builder mode: Claude wrote each stage and walked me through the parts an engineer would ask about, and I kept, changed, or rejected it before we moved on. [`BUILD_LOG.md`](BUILD_LOG.md) records each call, and [`DECISIONS.md`](DECISIONS.md) lists every design decision and why.

The decisions about the project were mine: who it's for, which alerts matter, counting every low rather than daytime ones, Robbins Reef for wind, adding southeast wind, email for delivery, and keeping it public. Claude wrote most of the code and did the digging through API details.

Some of the most useful moments came from things going wrong. The Battery's missing wind sensor, the flood-level datum, and a one-minute window mismatch all turned up by checking real responses rather than trusting the docs or my original plan. Claude also caught its own mistakes along the way, like an `.env` template whose comments would have been read as values. They're all in the decision log.

This is a spin-off of my [Port Boca Grande king tide alerts](https://github.com/sgraslandTIL/de-application): the same pipeline pattern applied to a new place. No code was copied.
