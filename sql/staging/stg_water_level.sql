-- Observed water level at The Battery, every 6 minutes.
-- Key: (station, time_utc). Daily pulls overlap by a day; the most recent
-- pull wins, because NOAA may have verified the reading since.
-- Nulls: the sensor sometimes reports no value (flags "1,1,1,1"). Those rows
-- are DROPPED: a missing reading says nothing about the water. The mart
-- shows the gap as a missing observation instead.
create or replace table stg_water_level as
with raw as (
    select p.station, p.file as source_file, p.pulled_at_utc,
           unnest(r.data) as rec
    from read_json('data/raw/noaa_water_level/*.json', filename = true) r
    join stg_pulls p on p.file = r.filename
)
select
    station,
    noaa_utc(rec.t)                     as time_utc,
    ny_time(noaa_utc(rec.t))            as time_local,
    nullif(rec.v, '')::double           as height_ft,
    case rec.q when 'v' then 'verified' when 'p' then 'preliminary' end as quality,
    rec.f                               as flags,
    source_file,
    pulled_at_utc
from raw
where nullif(rec.v, '') is not null
qualify row_number() over (partition by station, time_utc order by pulled_at_utc desc) = 1;
