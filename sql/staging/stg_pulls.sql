-- One row per API pull, from the manifest extract.py writes.
-- Staging joins raw files to this, so a file that isn't in the manifest
-- is ignored (and a test flags it).
create or replace table stg_pulls as
select
    source,
    station,
    file,
    pulled_at_utc::timestamptz                    as pulled_at_utc,
    nullif(window_start_utc, '')::timestamptz     as window_start_utc,
    nullif(window_end_utc, '')::timestamptz       as window_end_utc
from read_csv('data/raw/pulls.csv', all_varchar = true);
