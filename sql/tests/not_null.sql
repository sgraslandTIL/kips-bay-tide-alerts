-- No nulls in time, height, or flag columns.
select 'stg_tide_predictions' as tbl, time_utc::varchar as row_time from stg_tide_predictions
    where time_utc is null or height_ft is null or tide_type is null
union all select 'stg_battery_predictions', time_utc::varchar from stg_battery_predictions where time_utc is null or height_ft is null
union all select 'stg_water_level',  time_utc::varchar from stg_water_level   where time_utc is null or height_ft is null
union all select 'stg_wind_observed', time_utc::varchar from stg_wind_observed where time_utc is null or wind_speed_mph is null
union all select 'stg_wind_forecast', hour_start_utc::varchar from stg_wind_forecast where hour_start_utc is null
union all select 'mart_tide_alerts', time_utc::varchar from mart_tide_alerts
    where time_utc is null or height_ft is null or flag is null or reason is null
union all select 'mart_water_level_check', time_utc::varchar from mart_water_level_check
    where time_utc is null or predicted_ft is null;
