-- The Battery's own 6-minute predictions, to compare with what was observed.
-- Key: (station, time_utc), most recent pull wins. Nulls kept (see tests).
create or replace table stg_battery_predictions as
with raw as (
    select p.station, p.file as source_file, p.pulled_at_utc,
           unnest(r.predictions) as rec
    from read_json('data/raw/noaa_battery_predictions/*.json', filename = true) r
    join stg_pulls p on p.file = r.filename
)
select
    station,
    noaa_utc(rec.t)             as time_utc,
    ny_time(noaa_utc(rec.t))    as time_local,
    nullif(rec.v, '')::double   as height_ft,
    source_file,
    pulled_at_utc
from raw
qualify row_number() over (partition by station, time_utc order by pulled_at_utc desc) = 1;
