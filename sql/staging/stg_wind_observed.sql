-- Observed wind at Robbins Reef, every 6 minutes.
-- Units: NOAA sends knots; converted to mph (1 knot = 1.15078 mph).
-- Key: (station, time_utc), most recent pull wins.
-- Nulls: readings with no speed are dropped (same reasoning as water level).
create or replace table stg_wind_observed as
with raw as (
    select p.station, p.file as source_file, p.pulled_at_utc,
           unnest(r.data) as rec
    from read_json('data/raw/noaa_wind/*.json', filename = true) r
    join stg_pulls p on p.file = r.filename
)
select
    station,
    noaa_utc(rec.t)                                     as time_utc,
    ny_time(noaa_utc(rec.t))                            as time_local,
    round(nullif(rec.s, '')::double * 1.15078, 1)       as wind_speed_mph,
    round(nullif(rec.g, '')::double * 1.15078, 1)       as wind_gust_mph,
    nullif(rec.d, '')::double                           as wind_direction_deg,
    nullif(rec.dr, '')                                  as wind_direction,
    source_file,
    pulled_at_utc
from raw
where nullif(rec.s, '') is not null
qualify row_number() over (partition by station, time_utc order by pulled_at_utc desc) = 1;
