-- NWS hourly wind forecast for Waterside Plaza.
-- Wind speed arrives as text ("10 mph" or "10 to 15 mph"); parsed into a low
-- and a high. Alert rules use the HIGH end, so they err toward warning.
-- Key: hour_start_utc. Each daily pull re-forecasts the same hours; the most
-- recent forecast wins. Older pulls still supply hours that have passed.
-- Nulls: kept, so the parsing test catches any new text format.
create or replace table stg_wind_forecast as
with raw as (
    select p.station as grid_cell, p.file as source_file, p.pulled_at_utc,
           unnest(r.properties.periods) as rec
    from read_json('data/raw/nws_forecast_hourly/*.json', filename = true) r
    join stg_pulls p on p.file = r.filename
)
select
    rec.startTime::timestamptz                      as hour_start_utc,
    ny_time(rec.startTime::timestamptz)             as hour_start_local,
    rec.windSpeed                                   as wind_speed_text,
    wind_speed_low_mph(rec.windSpeed)               as wind_speed_low_mph,
    wind_speed_high_mph(rec.windSpeed)              as wind_speed_high_mph,
    rec.windDirection                               as wind_direction,
    compass_to_degrees(rec.windDirection)           as wind_direction_deg,
    grid_cell,
    source_file,
    pulled_at_utc
from raw
qualify row_number() over (partition by hour_start_utc order by pulled_at_utc desc) = 1;
