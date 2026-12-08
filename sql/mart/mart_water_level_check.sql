-- Predicted vs observed water level at The Battery for the past 7 days,
-- every 6 minutes. gap_ft = observed - predicted: positive means wind and
-- weather pushed water higher than the tide alone; negative means lower.
-- Observed wind at Robbins Reef is joined at the same 6-minute mark.
--
-- The 7 days end at the latest water-level pull (not the clock), so a
-- rebuild from the same raw files gives the same table.
-- Key: time_utc. Observed columns are NULL where the sensor had no reading.
create or replace table mart_water_level_check as
with as_of as (
    select max(pulled_at_utc) as as_of_utc
    from stg_pulls where source = 'noaa_water_level'
)
select
    p.time_utc,
    p.time_local,
    p.height_ft                         as predicted_ft,
    o.height_ft                         as observed_ft,
    round(o.height_ft - p.height_ft, 3) as gap_ft,
    o.quality                           as observed_quality,
    w.wind_speed_mph,
    w.wind_gust_mph,
    w.wind_direction
from stg_battery_predictions p
cross join as_of a
left join stg_water_level  o on o.time_utc = p.time_utc
left join stg_wind_observed w on w.time_utc = p.time_utc
where p.time_utc >  a.as_of_utc - interval 7 day
  and p.time_utc <= a.as_of_utc;
