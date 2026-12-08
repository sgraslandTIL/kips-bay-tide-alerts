"""Alerts: email new tide flags from the mart, and never send one twice.

Usage:
    python alerts.py            # send by email if SMTP settings exist,
                                # otherwise print the email (dry run)
    python alerts.py --dry-run  # always just print

Reads mart_tide_alerts from kips_bay.duckdb (run transform.py first).
A tide is alerted when:
  - its flag is high_water or low_tide,
  - it is at most `alerts.lead_days` days away (config/thresholds.yml), and
  - its alert key (flag + tide time in UTC) is not already in
    data/alerts/sent.csv.
All new alerts go out in ONE email. Only after the email is sent are the keys
added to sent.csv, so a failed send is retried on the next run, and a rerun
after a successful send sends nothing. In GitHub Actions, sent.csv is
committed back to the repo, so the record survives between runs.

Email settings come from environment variables (GitHub Actions secrets in CI,
a .env file locally): SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD,
ALERT_TO (comma-separated addresses). ALERT_FROM is optional.
"""
import csv
import os
import smtplib
import sys
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "kips_bay.duckdb"
SENT_LOG = ROOT / "data" / "alerts" / "sent.csv"
SENT_COLUMNS = ["alert_key", "tide_time_utc", "tide_time_local", "tide_type",
                "flag", "height_ft", "sent_at_utc"]
SMTP_SETTINGS = ["SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "ALERT_TO"]
REPO_URL = "https://github.com/sgraslandTIL/kips-bay-tide-alerts"


# --- Settings --------------------------------------------------------------

def load_dotenv():
    """Read KEY=value lines from .env into the environment, without
    overriding anything already set (so GitHub Actions secrets win)."""
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def smtp_configured():
    return all(os.environ.get(name) for name in SMTP_SETTINGS)


# --- Choosing what to send -------------------------------------------------

def already_sent():
    if not SENT_LOG.exists():
        return set()
    with SENT_LOG.open(newline="") as f:
        return {row["alert_key"] for row in csv.DictReader(f)}


def new_alerts(lead_days):
    """Flagged tides inside the lead window whose key hasn't been sent.
    The window is measured from the same as-of time the mart uses (the
    latest forecast pull), so results depend only on the raw files."""
    con = duckdb.connect(str(DB_PATH), read_only=True)
    rows = con.execute("""
        with as_of as (
            select max(pulled_at_utc) as t from stg_pulls
            where source = 'nws_forecast_hourly'
        )
        select flag || '|' || strftime(time_utc, '%Y-%m-%dT%H:%MZ') as alert_key,
               time_utc, time_local, tide_type, flag, height_ft, reason,
               max_wind_mph, max_wind_direction
        from mart_tide_alerts, as_of
        where flag <> 'none'
          and time_utc <= as_of.t + to_days(?)
        order by time_utc
    """, [lead_days]).fetchall()
    columns = ["alert_key", "time_utc", "time_local", "tide_type", "flag",
               "height_ft", "reason", "max_wind_mph", "max_wind_direction"]
    con.close()
    sent = already_sent()
    return [a for a in (dict(zip(columns, r)) for r in rows)
            if a["alert_key"] not in sent]


# --- Writing the email -----------------------------------------------------

def when(local_time):
    """e.g. 'Tuesday, December 22 at 1:39 PM'"""
    return f"{local_time:%A, %B} {local_time.day} at {local_time:%I:%M %p}".replace(" 0", " ")


def headline(alert):
    if alert["flag"] == "high_water":
        return "High water"
    return "Low tide, beach likely uncovered"


def write_email(alerts):
    first = alerts[0]
    if len(alerts) == 1:
        subject = f"Kips Bay tide alert: {headline(first).lower()}, {when(first['time_local'])}"
    else:
        subject = f"Kips Bay tide alerts: {len(alerts)} tides to know about, starting {when(first['time_local'])}"

    lines = [
        "Upcoming tides on the East River at Kips Bay and Waterside Plaza:",
        "",
    ]
    for a in alerts:
        lines.append(f"* {when(a['time_local'])}: {headline(a).lower()}")
        lines.append(f"  {a['reason']}")
        lines.append("")
    lines += [
        "Heights are feet above Mean Lower Low Water (MLLW), the average of "
        "the lowest daily tides, at the East 41st Street pier (NOAA station "
        "8518695). Times are New York time.",
        "",
        "Predictions come from NOAA, and wind forecasts from the National "
        "Weather Service. Strong or lasting wind can push the water higher or "
        "lower than predicted. This is a heads-up, not an official flood "
        "warning: for that, see weather.gov/okx.",
        "",
        f"How this works: {REPO_URL}",
    ]
    return subject, "\n".join(lines)


# --- Sending and recording -------------------------------------------------

def send(subject, body):
    to = [addr.strip() for addr in os.environ["ALERT_TO"].split(",") if addr.strip()]
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = os.environ.get("ALERT_FROM") or os.environ["SMTP_USER"]
    # Recipients go in Bcc, so people on the list don't see each other.
    msg["To"] = msg["From"]
    msg["Bcc"] = ", ".join(to)
    msg.set_content(body)

    host, port = os.environ["SMTP_HOST"], int(os.environ["SMTP_PORT"])
    # Port 465 starts encrypted; other ports (usually 587) upgrade with STARTTLS.
    if port == 465:
        server = smtplib.SMTP_SSL(host, port, timeout=30)
    else:
        server = smtplib.SMTP(host, port, timeout=30)
        server.starttls()
    with server:
        server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        server.send_message(msg)
    print(f"sent to {len(to)} recipient(s)")


def record_sent(alerts):
    SENT_LOG.parent.mkdir(parents=True, exist_ok=True)
    new_file = not SENT_LOG.exists()
    sent_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with SENT_LOG.open("a", newline="") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(SENT_COLUMNS)
        for a in alerts:
            writer.writerow([a["alert_key"], a["time_utc"].isoformat(),
                             a["time_local"].isoformat(), a["tide_type"],
                             a["flag"], a["height_ft"], sent_at])
    print(f"recorded {len(alerts)} alert(s) in {SENT_LOG.name}")


def main(dry_run):
    load_dotenv()
    lead_days = yaml.safe_load((ROOT / "config" / "thresholds.yml").read_text())["alerts"]["lead_days"]
    alerts = new_alerts(lead_days)
    if not alerts:
        print(f"no new alerts within {lead_days} days")
        return

    subject, body = write_email(alerts)
    if dry_run or not smtp_configured():
        reason = "--dry-run" if dry_run else "SMTP settings not set"
        print(f"DRY RUN ({reason}): nothing sent, nothing recorded\n")
        print(f"Subject: {subject}\n\n{body}")
        return

    send(subject, body)
    record_sent(alerts)


if __name__ == "__main__":
    main(dry_run="--dry-run" in sys.argv[1:])
