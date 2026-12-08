-- Reusable SQL functions. Loaded first, so staging and tests share one
-- definition of each rule.

-- NWS wind speed text -> mph. Seen formats: "10 mph" and "10 to 15 mph".
-- Anything else returns NULL, and the parsing test fails on it.
create or replace macro wind_speed_low_mph(txt) as
    try_cast(regexp_extract(txt, '^\s*(\d+)\s*(?:to\s*\d+\s*)?mph\s*$', 1) as integer);

create or replace macro wind_speed_high_mph(txt) as
    try_cast(coalesce(
        nullif(regexp_extract(txt, '^\s*\d+\s*to\s*(\d+)\s*mph\s*$', 1), ''),
        regexp_extract(txt, '^\s*(\d+)\s*mph\s*$', 1)
    ) as integer);

-- 16-point compass text -> degrees (N = 0, E = 90). Unknown text -> NULL.
create or replace macro compass_to_degrees(txt) as
    (list_position(['N','NNE','NE','ENE','E','ESE','SE','SSE',
                    'S','SSW','SW','WSW','W','WNW','NW','NNW'], txt) - 1) * 22.5;

-- NOAA text time requested with time_zone=gmt ("2026-12-08 20:00") -> UTC.
create or replace macro noaa_utc(txt) as
    timezone('UTC', strptime(txt, '%Y-%m-%d %H:%M'));

-- UTC -> New York wall-clock time (handles daylight saving).
create or replace macro ny_time(ts) as timezone('America/New_York', ts);
