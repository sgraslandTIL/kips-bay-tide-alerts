"""Stage 2 test: the last 24 hours of observed wind.

The Battery (8518750) has no wind sensor, so this uses Robbins Reef
(8530973) in the upper harbor, about 7 miles southwest of Kips Bay.
"""
from _common import noaa, save_raw

STATION = "8530973"  # Robbins Reef

r = noaa({
    "product": "wind",
    "station": STATION,
    "range": "24",
    "units": "english",       # wind speed comes back in KNOTS, not mph
    "time_zone": "lst_ldt",
})
save_raw("noaa_wind", STATION, r)
