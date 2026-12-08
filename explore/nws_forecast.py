"""Stage 2 test: NWS hourly forecast for Waterside Plaza.

NWS works in two steps: /points turns a latitude and longitude into a
forecast grid cell, then that cell's hourly forecast URL gives the data.
"""
import time

from _common import SETTINGS, get, save_raw

loc = SETTINGS["location"]
geo = {"Accept": "application/geo+json"}

point = get(f"https://api.weather.gov/points/{loc['latitude']},{loc['longitude']}", headers=geo)
save_raw("nws_points", "waterside_plaza", point)

props = point.json()["properties"]
print("grid cell:", props["gridId"], props["gridX"], props["gridY"])

time.sleep(1)

forecast = get(props["forecastHourly"], headers=geo)
save_raw("nws_forecast_hourly", f"{props['gridId']}_{props['gridX']}_{props['gridY']}", forecast)
