-- every hand-labelled ingredient must get exactly the allergens we expect
-- (nutmeg is not a nut, coconut milk is not milk, soy sauce has wheat in it)
with g as (
    select name, list_sort(coalesce(string_split(nullif(expected_allergens, ''), '|'), [])) as expected
    from {{ ref('golden_ingredients') }}
),
got as (
    select g.name, g.expected,
           list_sort(list_distinct(coalesce(list(r.tag) filter (where r.tag is not null), []))) as got
    from g
    left join {{ ref('tag_rules') }} r
      on r.rule_type = 'allergen'
     and regexp_matches(g.name, r.pattern)
     and not regexp_matches(g.name, r.exclude_pattern)
    group by all
)
select * from got where expected <> got
