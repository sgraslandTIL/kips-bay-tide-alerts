-- Every staged row falls inside the time window its pull asked for.
with rows as (
              select source_file, time_utc       as t from stg_tide_predictions
    union all select source_file, time_utc            from stg_battery_predictions
    union all select source_file, time_utc            from stg_water_level
    union all select source_file, time_utc            from stg_wind_observed
    union all select source_file, hour_start_utc      from stg_wind_forecast
)
select r.source_file, r.t
from rows r
join stg_pulls p on p.file = r.source_file
where r.t < p.window_start_utc or r.t > p.window_end_utc;
