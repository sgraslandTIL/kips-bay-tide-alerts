"""Stage 2 test: high and low tide predictions for East 41st Street Pier.

Station 8518695 is a subordinate station: NOAA derives it from The Battery
(8518750) with time and height offsets, so only high/low times exist.
"""
from datetime import date, timedelta
import time

from _common import noaa, save_raw

STATION = "8518695"
start = date.today()
end = start + timedelta(days=14)

r = noaa({
    "product": "predictions",
    "station": STATION,
    "begin_date": start.strftime("%Y%m%d"),
    "end_date": end.strftime("%Y%m%d"),
    "datum": "MLLW",
    "units": "english",       # feet
    "time_zone": "lst_ldt",   # New York local time, with daylight saving
    "interval": "hilo",
})
save_raw("noaa_predictions", f"{STATION}_hilo", r)
