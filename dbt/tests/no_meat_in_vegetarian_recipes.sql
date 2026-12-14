-- independent check on the raw text: a recipe we call vegetarian must not mention common meats or fish
select r.recipe_id, r.title, f.raw_line
from {{ ref('dim_recipe') }} r
join {{ ref('fact_recipe_ingredient') }} f using (recipe_id)
where r.is_vegetarian
  and regexp_matches(lower(f.raw_line), '\b(chickens?|beef|pork|bacon|hams?|turkeys?|sausages?|lamb|steaks?|shrimps?|salmon|tuna|anchovies|chuck|sirloin|pastrami|squid|octopus|calamari|rib[ -]?eye|prime rib|pot roast|fillets?)\b')
  and not regexp_matches(lower(f.raw_line), 'vegetarian|vegan|meatless|plant[- ]based|imitation|tofurky|beefsteak tomato|steak sauce|steak seasoning|vegetable|cauliflower|cabbage|mushroom|eggplant|tofu')
