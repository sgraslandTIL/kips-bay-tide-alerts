"""Stage 2 test: the last 24 hours of observed water level at The Battery.

Compared with the prediction, the gap shows the wind and weather effect.
"""
from _common import noaa, save_raw

STATION = "8518750"  # The Battery: about 4 miles south of Kips Bay

r = noaa({
    "product": "water_level",
    "station": STATION,
    "range": "24",            # the last 24 hours
    "datum": "MLLW",
    "units": "english",       # feet
    "time_zone": "lst_ldt",
})
save_raw("noaa_water_level", STATION, r)
