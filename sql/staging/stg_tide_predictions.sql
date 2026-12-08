-- High and low tide predictions for East 41st Street Pier.
-- Key: (station, time_utc). The same tide appears in several weekly pulls;
-- predictions don't change, but we keep the most recent pull.
-- Nulls: none expected. They are kept, not dropped, so the not-null test
-- fails loudly if NOAA ever sends one.
create or replace table stg_tide_predictions as
with raw as (
    select p.station, p.file as source_file, p.pulled_at_utc,
           unnest(r.predictions) as rec
    from read_json('data/raw/noaa_predictions/*.json', filename = true) r
    join stg_pulls p on p.file = r.filename
)
select
    station,
    noaa_utc(rec.t)                         as time_utc,
    ny_time(noaa_utc(rec.t))                as time_local,
    nullif(rec.v, '')::double               as height_ft,
    case rec.type when 'H' then 'high' when 'L' then 'low' end as tide_type,
    source_file,
    pulled_at_utc
from raw
qualify row_number() over (partition by station, time_utc order by pulled_at_utc desc) = 1;
