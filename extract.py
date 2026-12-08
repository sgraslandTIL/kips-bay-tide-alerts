"""Extract: pull raw data from NOAA and NWS and save it exactly as returned.

Usage:
    python extract.py weekly   # tide predictions for the next 14 days
    python extract.py daily    # wind forecast, plus the last 48 hours of
                               # observed water level, observed wind, and
                               # The Battery's predictions for comparison
    python extract.py all      # both

Every response is written byte-for-byte to data/raw/<source>/ with the UTC
pull time in the file name, so a new pull never overwrites an old one.
Each pull also adds one row to data/raw/pulls.csv saying what was asked for
(station, time window, URL). Staging reads that file to find the raw files
and to test that every row falls inside the window that was requested.

All NOAA times are requested in GMT (UTC). Staging converts to New York time.
"""
import csv
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent
CFG = yaml.safe_load((ROOT / "config" / "settings.yml").read_text())
RAW = ROOT / "data" / "raw"
MANIFEST = RAW / "pulls.csv"
MANIFEST_COLUMNS = ["pulled_at_utc", "source", "station", "file",
                    "window_start_utc", "window_end_utc", "url"]

NOAA_URL = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
NWS_URL = "https://api.weather.gov"
# NWS requires a User-Agent with contact details; NOAA gets the same string.
USER_AGENT = f"{CFG['app_name']} ({CFG['contact']})"
PAUSE_SECONDS = 1   # wait between requests, to be polite to both services
RETRY_WAIT_SECONDS = 5


# --- HTTP ------------------------------------------------------------------

def get(url, params=None, headers=None):
    """One GET request, retried once after a short wait if the server
    has a temporary problem (5xx, timeout, dropped connection).
    Anything else, like a 404 or a bad parameter, fails straight away."""
    headers = {"User-Agent": USER_AGENT, **(headers or {})}
    for attempt in (1, 2):
        try:
            response = requests.get(url, params=params, headers=headers, timeout=30)
        except (requests.ConnectionError, requests.Timeout):
            if attempt == 2:
                raise
        else:
            if response.status_code < 500 or attempt == 2:
                response.raise_for_status()
                return response
        print(f"  temporary failure, retrying once in {RETRY_WAIT_SECONDS}s")
        time.sleep(RETRY_WAIT_SECONDS)


# --- Saving ----------------------------------------------------------------

def utc_text(moment):
    """A datetime as ISO text in UTC, for the manifest. Blank if None."""
    return moment.astimezone(timezone.utc).isoformat(timespec="minutes") if moment else ""


def save(source, station, response, window_start, window_end):
    """Write the body unchanged and record the pull in the manifest."""
    pulled_at = datetime.now(timezone.utc)
    folder = RAW / source
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{station}_{pulled_at:%Y%m%dT%H%M%SZ}.json"
    path.write_bytes(response.content)

    new_manifest = not MANIFEST.exists()
    with MANIFEST.open("a", newline="") as f:
        writer = csv.writer(f)
        if new_manifest:
            writer.writerow(MANIFEST_COLUMNS)
        writer.writerow([
            utc_text(pulled_at), source, station, path.relative_to(ROOT).as_posix(),
            utc_text(window_start), utc_text(window_end), response.url,
        ])
    print(f"  saved {path.relative_to(ROOT)} ({len(response.content):,} bytes)")


# --- NOAA ------------------------------------------------------------------

def noaa(source, station, start, end, **params):
    """Pull one NOAA product for one station and time window (UTC)."""
    query = {
        "application": CFG["app_name"],
        "format": "json",
        "station": station,
        "begin_date": start.strftime("%Y%m%d %H:%M"),
        "end_date": end.strftime("%Y%m%d %H:%M"),
        "time_zone": "gmt",
        "units": "english",   # feet; wind speed in knots
        **params,
    }
    response = get(NOAA_URL, params=query)
    # NOAA can answer HTTP 200 with an error message in the body.
    body = response.json()
    if "error" in body:
        raise RuntimeError(f"NOAA {source} {station}: {body['error'].get('message')}")
    save(source, station, response, start, end)


# --- NWS -------------------------------------------------------------------

def nws_forecast():
    """Two steps: /points maps the location to a forecast grid cell, then
    that cell's hourly forecast gives the wind. Both responses are saved.
    The forecast's own first and last hours become its window."""
    loc = CFG["location"]
    geo = {"Accept": "application/geo+json"}

    point = get(f"{NWS_URL}/points/{loc['latitude']},{loc['longitude']}", headers=geo)
    save("nws_points", "waterside_plaza", point, None, None)
    props = point.json()["properties"]
    cell = f"{props['gridId']}_{props['gridX']}_{props['gridY']}"

    time.sleep(PAUSE_SECONDS)
    forecast = get(props["forecastHourly"], headers=geo)
    periods = forecast.json()["properties"]["periods"]
    if not periods:
        raise RuntimeError("NWS hourly forecast came back with no periods")
    save("nws_forecast_hourly", cell, forecast,
         datetime.fromisoformat(periods[0]["startTime"]),
         datetime.fromisoformat(periods[-1]["endTime"]))


# --- Jobs ------------------------------------------------------------------

def weekly_pulls(now):
    """The next N days of high and low tide predictions at Kips Bay."""
    start = now.replace(minute=0)
    end = start + timedelta(days=CFG["windows"]["prediction_days"])
    return [
        ("tide predictions", lambda: noaa(
            "noaa_predictions", CFG["stations"]["tide_predictions"], start, end,
            product="predictions", datum="MLLW", interval="hilo")),
    ]


def daily_pulls(now):
    """The wind forecast, and the last N hours of what actually happened.
    The Battery's 6-minute predictions cover the same window as its observed
    water level, so the mart can compare them reading for reading."""
    end = now
    start = end - timedelta(hours=CFG["windows"]["observed_hours"])
    st = CFG["stations"]
    return [
        ("wind forecast", nws_forecast),
        ("observed water level", lambda: noaa(
            "noaa_water_level", st["water_level"], start, end,
            product="water_level", datum="MLLW")),
        ("Battery predictions", lambda: noaa(
            "noaa_battery_predictions", st["water_level"], start, end,
            product="predictions", datum="MLLW", interval="6")),
        ("observed wind", lambda: noaa(
            "noaa_wind", st["wind"], start, end, product="wind")),
    ]


def main(job):
    # Round down to a 6-minute mark (:00, :06, :12 ...). NOAA's 6-minute data
    # sits on those marks, so the window edges line up with real readings.
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    now -= timedelta(minutes=now.minute % 6)
    pulls = {"weekly": weekly_pulls, "daily": daily_pulls,
             "all": lambda n: weekly_pulls(n) + daily_pulls(n)}[job](now)

    failures = []
    for i, (name, pull) in enumerate(pulls):
        if i:
            time.sleep(PAUSE_SECONDS)
        print(f"{name}:")
        try:
            pull()
        except Exception as error:   # keep going, so one bad source
            failures.append(name)     # doesn't block the others
            print(f"  FAILED: {error}")

    if failures:
        # A non-zero exit makes the GitHub Actions run show as failed.
        sys.exit(f"{len(failures)} of {len(pulls)} pulls failed: {', '.join(failures)}")
    print(f"all {len(pulls)} pulls succeeded")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("weekly", "daily", "all"):
        sys.exit(__doc__)
    main(sys.argv[1])
