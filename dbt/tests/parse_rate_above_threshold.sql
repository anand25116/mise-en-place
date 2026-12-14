-- fails if fewer than var('min_parse_rate') of ingredient lines got a name
select count(*) filter (where is_unparsed) * 1.0 / count(*) as unparsed_share
from {{ ref('fact_recipe_ingredient') }}
having count(*) filter (where is_unparsed) * 1.0 / count(*) > 1 - {{ var('min_parse_rate') }}
