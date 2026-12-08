-- Every raw file is recorded in pulls.csv, and every manifest row has a file.
select file, 'raw file missing from pulls.csv' as problem
from glob('data/raw/*/*.json') g
where file not in (select file from stg_pulls)
union all
select file, 'manifest row has no file' from stg_pulls
where file not in (select file from glob('data/raw/*/*.json'));
