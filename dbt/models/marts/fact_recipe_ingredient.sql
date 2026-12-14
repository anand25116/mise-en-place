-- one row per ingredient line. Allergen and diet tags are read from the WHOLE raw line,
-- plus the parsed singular name (so 'chickens' matches 'chicken'), so "margarine or butter" and "oil (peanut or sesame)" are caught.
with lines as (
    select
        l.*,
        coalesce(s.canonical, l.parsed_name) as ingredient,
        regexp_replace(lower(l.raw_line), '[®™©]', '', 'g') || ' | ' || coalesce(l.parsed_name, '') as raw_lower
    from {{ ref('stg_ingredient_lines') }} l
    left join {{ ref('ingredient_synonyms') }} s on s.name = l.parsed_name
),
tags as (
    select l.recipe_id, l.line_no, r.rule_type, r.tag
    from lines l
    join {{ ref('tag_rules') }} r
      on regexp_matches(l.raw_lower, r.pattern)
     and not regexp_matches(l.raw_lower, r.exclude_pattern)
)
select
    l.recipe_id,
    l.line_no,
    l.raw_line,
    md5(l.ingredient)                                                            as ingredient_key,
    l.ingredient,
    l.qty, l.qty_max, l.unit, l.pack_size, l.pack_unit,
    l.is_optional,
    l.parsed_name is null                                                        as is_unparsed,
    coalesce(list_sort(list_distinct(list(t.tag) filter (where t.rule_type = 'allergen'))), []) as allergens,
    coalesce(bool_or(t.rule_type = 'meat'), false)                               as is_meat,
    coalesce(bool_or(t.tag in ('fish', 'shellfish')), false)                     as is_seafood,
    coalesce(bool_or(t.tag in ('milk', 'egg', 'honey')), false)                  as is_animal_product
from lines l
left join tags t on t.recipe_id = l.recipe_id and t.line_no = l.line_no
group by all
