-- No duplicate keys in staging or mart.
select 'stg_tide_predictions' as tbl, time_utc::varchar as key, count(*) as n from stg_tide_predictions group by station, time_utc having n > 1
union all select 'stg_battery_predictions', time_utc::varchar, count(*) from stg_battery_predictions group by station, time_utc having count(*) > 1
union all select 'stg_water_level',         time_utc::varchar, count(*) from stg_water_level         group by station, time_utc having count(*) > 1
union all select 'stg_wind_observed',       time_utc::varchar, count(*) from stg_wind_observed       group by station, time_utc having count(*) > 1
union all select 'stg_wind_forecast',       hour_start_utc::varchar, count(*) from stg_wind_forecast group by hour_start_utc having count(*) > 1
union all select 'stg_pulls',               file,              count(*) from stg_pulls               group by file having count(*) > 1
union all select 'mart_tide_alerts',        time_utc::varchar, count(*) from mart_tide_alerts        group by time_utc having count(*) > 1
union all select 'mart_water_level_check',  time_utc::varchar, count(*) from mart_water_level_check  group by time_utc having count(*) > 1;
