-- one row per recipe x allergen: can someone with this allergy eat it?
select
    r.recipe_id,
    a.allergen,
    not list_contains(r.allergens, a.allergen) and not r.has_unparsed_line as is_safe
from {{ ref('dim_recipe') }} r
cross join (select distinct tag as allergen from {{ ref('tag_rules') }} where rule_type = 'allergen') a
