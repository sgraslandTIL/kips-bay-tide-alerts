-- One row per upcoming high and low tide at East 41st Street Pier, with the
-- forecast wind in the hours before it, a flag and a plain-language reason.
--
-- "Upcoming" is measured from the latest forecast pull, not the clock, so
-- rebuilding from the same raw files always gives the same table.
-- Thresholds come from config/thresholds.yml (loaded as `thresholds`).
-- Key: time_utc.
create or replace table mart_tide_alerts as
with as_of as (
    select max(pulled_at_utc) as as_of_utc
    from stg_pulls where source = 'nws_forecast_hourly'
),
upcoming as (
    select p.*
    from stg_tide_predictions p, as_of
    where p.time_utc >= as_of.as_of_utc
),
-- Forecast hours in the lookback window before each tide (hour starts
-- inside (tide - lookback, tide]).
wind as (
    select
        u.time_utc,
        count(w.hour_start_utc)                                   as forecast_hours,
        count(*) filter (where list_contains(t.wind_onshore_directions, w.wind_direction)
                           and w.wind_speed_high_mph >= t.wind_speed_mph)  as onshore_hours,
        count(*) filter (where list_contains(t.wind_offshore_directions, w.wind_direction)
                           and w.wind_speed_high_mph >= t.wind_speed_mph)  as offshore_hours,
        max(w.wind_speed_high_mph)                                as max_wind_mph,
        -- the direction of the strongest forecast hour, for the message
        arg_max(w.wind_direction, w.wind_speed_high_mph)          as max_wind_direction
    from upcoming u
    cross join thresholds t
    left join stg_wind_forecast w
           on w.hour_start_utc >  u.time_utc - to_hours(t.wind_lookback_hours)
          and w.hour_start_utc <= u.time_utc
    group by u.time_utc
),
flagged as (
    select
        u.station, u.time_utc, u.time_local, u.tide_type, u.height_ft,
        w.forecast_hours, w.onshore_hours, w.offshore_hours,
        w.max_wind_mph, w.max_wind_direction,
        case
            when u.tide_type = 'high' and u.height_ft > t.high_extreme_ft
                then 'height'
            when u.tide_type = 'high' and u.height_ft > t.high_with_onshore_wind_ft
                 and w.onshore_hours >= t.wind_min_hours
                then 'height_and_wind'
            when u.tide_type = 'low' and u.height_ft < t.low_beach_ft
                then 'height'
            when u.tide_type = 'low' and u.height_ft < t.low_with_offshore_wind_ft
                 and w.offshore_hours >= t.wind_min_hours
                then 'height_and_wind'
        end as trigger,
        t.*
    from upcoming u
    join wind w using (time_utc)
    cross join thresholds t
)
select
    station,
    time_utc,
    time_local,
    tide_type,
    height_ft,
    forecast_hours,
    onshore_hours,
    offshore_hours,
    max_wind_mph,
    max_wind_direction,
    case
        when trigger is null       then 'none'
        when tide_type = 'high'    then 'high_water'
        else                            'low_tide'
    end as flag,
    case
        when tide_type = 'high' and trigger = 'height' then printf(
            'Predicted high tide of %.2f ft is above %.1f ft, about the level where minor flooding starts at The Battery.',
            height_ft, high_extreme_ft)
        when tide_type = 'high' and trigger = 'height_and_wind' then printf(
            'Predicted high tide of %.2f ft, with %d of the %d hours before it forecast to have northeast to southeast wind of %d mph or more. That wind can push water above the prediction.',
            height_ft, onshore_hours, wind_lookback_hours, wind_speed_mph)
        when tide_type = 'low' and trigger = 'height' then printf(
            'Predicted low tide of %.2f ft is below %.1f ft, low enough to uncover the beach.',
            height_ft, low_beach_ft)
        when tide_type = 'low' and trigger = 'height_and_wind' then printf(
            'Predicted low tide of %.2f ft, with %d of the %d hours before it forecast to have west or northwest wind of %d mph or more. That wind can push water out, below the prediction.',
            height_ft, offshore_hours, wind_lookback_hours, wind_speed_mph)
        when forecast_hours = 0 then
            'Within the normal range. No wind forecast covers this tide yet.'
        else
            'Within the normal range.'
    end as reason
from flagged;
