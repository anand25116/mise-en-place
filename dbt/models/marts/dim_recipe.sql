-- one row per recipe with its allergen and diet flags.
-- Fail-safe rule: a recipe with any line we could not parse is never called free of anything.
with lines as (
    select recipe_id, is_unparsed, allergens, is_meat, is_seafood, is_animal_product
    from {{ ref('fact_recipe_ingredient') }}
),
agg as (
    select
        recipe_id,
        count(*)                                                  as n_ingredients,
        bool_or(is_unparsed)                                      as has_unparsed_line,
        list_sort(list_distinct(flatten(list(allergens)))) as allergens,
        bool_or(is_meat) is true                                  as has_meat,
        bool_or(is_seafood) is true                               as has_seafood,
        bool_or(is_animal_product) is true                        as has_animal_product
    from lines
    group by recipe_id
)
select
    r.*,
    a.n_ingredients,
    a.has_unparsed_line,
    a.allergens,
    not a.has_unparsed_line and not a.has_meat and not a.has_seafood                          as is_vegetarian,
    not a.has_unparsed_line and not a.has_meat and not a.has_seafood and not a.has_animal_product as is_vegan,
    r.category in ('main-dish', 'meat-and-poultry', 'seafood', 'soups-stews-and-chili', 'world-cuisine', 'pasta-and-noodles')
      and not regexp_matches(lower(r.title), '{{ var("not_a_dinner") }}')
      and not (regexp_matches(lower(r.title), '{{ var("component_suffix") }}')
               and not regexp_matches(lower(r.title), '\b(with|over|in|on|and|smothered)\b'))                     as is_dinner
from {{ ref('stg_recipes') }} r
join agg a using (recipe_id)
