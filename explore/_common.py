"""Small helpers shared by the Stage 2 test scripts.

Every script makes one request per need and saves the response exactly as
returned, so we can inspect its shape before building the real pipeline.
"""
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = yaml.safe_load((ROOT / "config" / "settings.yml").read_text())

# NWS requires a User-Agent with contact details; NOAA gets the same string.
USER_AGENT = f"{SETTINGS['app_name']} ({SETTINGS['contact']})"
NOAA_URL = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"


def get(url, params=None, headers=None):
    """One GET request. Raises on HTTP errors; returns the response."""
    h = {"User-Agent": USER_AGENT, **(headers or {})}
    r = requests.get(url, params=params, headers=h, timeout=30)
    r.raise_for_status()
    return r


def noaa(params):
    """Call the NOAA CO-OPS data API. NOAA can answer HTTP 200 with an
    {"error": ...} body, so check for that too."""
    full = {"application": SETTINGS["app_name"], "format": "json", **params}
    r = get(NOAA_URL, params=full)
    body = r.json()
    if "error" in body:
        raise RuntimeError(f"NOAA error for {params}: {body['error']}")
    return r


def save_raw(source, name, response):
    """Write the response body byte-for-byte to explore/samples/<source>/,
    with the UTC pull time in the file name so pulls never overwrite."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = ROOT / "explore" / "samples" / source
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}_{stamp}.json"
    path.write_bytes(response.content)
    print(f"saved {path.relative_to(ROOT)} ({len(response.content):,} bytes)")
    return path
