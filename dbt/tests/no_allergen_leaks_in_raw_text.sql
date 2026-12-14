-- independent check on the RAW ingredient text, before parsing:
-- a recipe we call safe for an allergy must not mention that allergy's most obvious words anywhere.
-- each allergen has its own exceptions, so "almond milk" is skipped for milk but still checked for tree nuts.
with words(allergen, pat, except_pat) as (
    values ('peanut',    'peanut', '^$'),
           ('tree_nut',  '\b(almonds?|walnuts?|pecans?|cashews?|pistachios?|hazelnuts?)\b', '^$'),
           ('shellfish', '\b(shrimps?|crab|lobster|prawns?|scallops?)\b', 'imitation crab'),
           ('sesame',    'sesame|tahini', '^$'),
           ('egg',       '\beggs?\b', 'eggplant|egg[- ]free|egg replacer|vegan'),
           ('fish',      '\b(salmon|tuna|anchov|cod|tilapia|fish sauce)', 'vegan|vegetarian'),
           ('soy',       '\bsoy\b|tofu|miso', '^$'),
           ('milk',      '\b(milk|butter|cheese|cream)\b',
                         '(almond|coconut|soy|oat|rice|cashew|vegan|dairy[- ]free|non[- ]dairy|peanut|nut|sunflower|cocoa|shea)[ -](milk|butter|cheese|cream)|cream of tartar|butternut|butter (bean|lettuce)|cream of coconut|vegan|plant[- ]based'),
           ('wheat',     '\b(flour|bread|pasta|spaghetti|noodles?|wheat)\b',
                         'gluten[- ]free|chickpea[^,]*flour|(rice|almond|coconut|corn|tapioca|potato|chickpea|cassava|buckwheat|oat|sorghum) (flour|noodles?|pasta|bread)|cornflour|rice noodle|glass noodle|cellophane noodle|shirataki|zucchini noodle|sweet potato noodle|kelp noodle')
)
select s.recipe_id, s.allergen, f.raw_line
from {{ ref('recipe_allergen_safety') }} s
join words w using (allergen)
join {{ ref('fact_recipe_ingredient') }} f using (recipe_id)
where s.is_safe
  and regexp_matches(lower(f.raw_line), w.pat)
  and not regexp_matches(lower(f.raw_line), w.except_pat)
