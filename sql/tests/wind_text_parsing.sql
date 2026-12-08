-- The NWS wind-speed parser handles every format: known examples, plus every
-- text actually seen in raw data. Any row returned is a parsing failure.
with examples(txt, low, high) as (values
    ('10 mph',        10, 10),
    ('0 mph',          0,  0),
    ('10 to 15 mph',  10, 15),
    ('5 to 10 mph',    5, 10),
    ('25 mph',        25, 25)
)
select txt, 'example parsed wrong' as problem from examples
where wind_speed_low_mph(txt) is distinct from low
   or wind_speed_high_mph(txt) is distinct from high
union all
select wind_speed_text, 'raw text did not parse' from stg_wind_forecast
where wind_speed_low_mph is null or wind_speed_high_mph is null
union all
select wind_direction, 'raw direction did not parse' from stg_wind_forecast
where wind_direction_deg is null;
