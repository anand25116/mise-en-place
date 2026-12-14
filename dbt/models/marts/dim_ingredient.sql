-- one row per canonical ingredient, with every allergen and diet tag the rules give it
with names as (
    select coalesce(s.canonical, l.parsed_name) as ingredient, count(*) as n_lines
    from {{ ref('stg_ingredient_lines') }} l
    left join {{ ref('ingredient_synonyms') }} s on s.name = l.parsed_name
    where l.parsed_name is not null
    group by 1
),
tags as (
    select n.ingredient, r.rule_type, r.tag
    from names n
    join {{ ref('tag_rules') }} r
      on regexp_matches(n.ingredient, r.pattern)
     and not regexp_matches(n.ingredient, r.exclude_pattern)
)
select
    md5(n.ingredient)                                                         as ingredient_key,
    n.ingredient,
    n.n_lines,
    coalesce(list_sort(list(t.tag) filter (where t.rule_type = 'allergen')), []) as allergens,
    bool_or(t.rule_type = 'meat') is true                                     as is_meat,
    bool_or(t.tag in ('fish', 'shellfish')) is true                          as is_seafood,
    bool_or(t.tag in ('milk', 'egg', 'honey')) is true                       as is_animal_product
from names n
left join tags t using (ingredient)
group by all
