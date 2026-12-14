# Mise en Place

A data pipeline that turns 32,719 free-text recipes into allergen and diet labels you can test,
plus a planner that picks one week of dinners a whole family can eat.

The hard part is the data. An ingredient line like `3 tablespoons margarine or butter` or
`1 (14 ounce) package vegetarian ground beef substitute` has to become a clean ingredient with
the right allergens, and a mistake means a vegetarian gets chicken or someone with a milk
allergy gets butter. So the tags are rules in a seed file, and dbt tests check them on every run.

```
recipe.csv (Hugging Face)
  -> bronze   pipeline/ingest.py   raw rows as parquet, sha256 + load time
  -> silver   pipeline/parse.py    quantity, unit, pack size, ingredient name for 311,060 lines
  -> gold     dbt (DuckDB)         fact_recipe_ingredient, dim_recipe, dim_ingredient, recipe_allergen_safety
  -> tests    dbt build            15 data tests; a failure stops the run
  -> planner  planner/plan.py      weekly plan + a 500-family simulation
  -> web      web/pool.json + web/planner.js, the same planner in the browser
```

## Run it

```bash
pip install -r requirements.txt
make all     # download, bronze, silver, dbt build (models + tests), simulate, export
make test    # the browser planner must make the same plans as the Python one
```

GitHub Actions runs the whole thing on every pull request and every Monday.

## What gets tested

| Test | What it guards |
|---|---|
| `parse_rate_above_threshold` | at least 99% of lines get an ingredient name (now 99.98%) |
| `golden_ingredients_tagged_correctly` | about 70 hand-labelled ingredients get exactly the expected allergens: nutmeg is not a nut, coconut milk is not milk, soy sauce has wheat |
| `no_allergen_leaks_in_raw_text` | no recipe is called milk-free (or egg-, peanut-free...) while its raw text names that food |
| `no_meat_in_vegetarian_recipes` | no recipe labelled vegetarian mentions a meat or seafood word |
| schema tests | keys unique and not null, ratings 0 to 5, every line belongs to a recipe, allergens from the fixed list |

One rule is built in: if any line of a recipe could not be parsed, the recipe is never called free
of anything. 55 recipes fall into that bucket.

## Bugs the tests caught

These all made it into an early build. Each one now has a test or a golden row so it stays fixed.
The full list is in [`reports/bugs_caught.json`](reports/bugs_caught.json).

- **Plurals.** "2 whole chickens" did not match `chicken`, so a roast chicken was labelled vegetarian
  and planned for a vegetarian.
- **"Or" and brackets.** "margarine or butter" and "oil (peanut or sesame)" lost the allergen after
  the second word. 146 lines on the first run.
- **Cuts with no animal named.** Chuck roast, sirloin, prime rib, pastrami.
- **Hidden allergens.** Pesto (milk, nuts), ranch (milk), hoisin (soy, wheat), cream of mushroom soup (wheat).
- **"Flour or corn tortillas".** The corn tortilla exception also hid the flour tortilla, so the
  recipe was called wheat-free.
- **Meat substitutes.** "vegetarian ground beef substitute" was parsed as ground beef.
- **False alarms.** Cauliflower "steaks", scalloped potatoes, custard powder.
- **Drinks as dinner.** The first plan served margaritas, because the source files them under world cuisine.

## The planner

For each night it picks the fewest dishes that feed everyone, preferring dishes that reuse
groceries already on the list, and never the same main ingredient or kind of dish more than twice a week.

Simulated on 500 random families (2 to 5 people, 15% vegetarian, 5% vegan, 30% with one allergy):

| | Median groceries for the week | Dishes cooked per night |
|---|---|---|
| Everyone picks their own dinners | 110 | 3.9 |
| One shared dish a night, no grocery reuse | 41 | 1 |
| Mise en Place | 22 | 1 |

Every family got one dinner everyone could eat on all 7 nights. The cost is that the shared
dish follows the strictest diet at the table. These are simulated families, not real households.

## Limits

Labels come from recipe text, not product labels. A store-bought ingredient can contain
allergens its name does not show. This is a data engineering project, not medical advice.

## Data and credit

Recipes: [Shengtao/recipe](https://huggingface.co/datasets/Shengtao/recipe) on Hugging Face (MIT),
scraped from Allrecipes. The idea grew out of VennPlate, a hackathon app for planning meals that
fit everyone at the table. This is a new, data-first rebuild of that idea.
