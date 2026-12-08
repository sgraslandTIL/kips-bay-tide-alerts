-- Flags are one of the known values, and highs/lows only get their own flag.
select time_utc, tide_type, flag from mart_tide_alerts
where flag not in ('none', 'high_water', 'low_tide')
   or (flag = 'high_water' and tide_type <> 'high')
   or (flag = 'low_tide'   and tide_type <> 'low');
