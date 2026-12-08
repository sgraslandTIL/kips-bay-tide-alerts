-- Every staging table has at least one row.
select tbl from (
              select 'stg_pulls'               as tbl, count(*) as n from stg_pulls
    union all select 'stg_tide_predictions',            count(*) from stg_tide_predictions
    union all select 'stg_battery_predictions',         count(*) from stg_battery_predictions
    union all select 'stg_water_level',                 count(*) from stg_water_level
    union all select 'stg_wind_observed',               count(*) from stg_wind_observed
    union all select 'stg_wind_forecast',               count(*) from stg_wind_forecast
)
where n = 0;
