"""Write the planner's recipe pool as one compact JSON file for the browser (web/pool.json)."""
import json
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).parent))
from plan import ALLERGENS, load_pool  # noqa: E402


def main(db="data/warehouse.duckdb", out="web/pool.json"):
    pool = load_pool(db)
    con = duckdb.connect(db, read_only=True)
    urls = dict(con.sql(f"select recipe_id, url from dim_recipe where recipe_id in ({','.join(str(r.id) for r in pool)})").fetchall())
    vocab = sorted(set().union(*[r.ingredients for r in pool]))
    idx = {v: i for i, v in enumerate(vocab)}
    recipes = []
    for r in pool:
        mask = sum(1 << ALLERGENS.index(a) for a in r.allergens if a in ALLERGENS)
        flags = (1 if r.vegetarian else 0) | (2 if r.vegan else 0) | (4 if r.unparsed else 0)
        recipes.append([r.id, r.title, r.rating, r.n_ratings, mask, flags, r.main, r.style,
                        sorted(idx[i] for i in r.ingredients), urls[r.id].split("/recipe/")[1].strip("/")])
    doc = {"allergens": ALLERGENS, "ingredients": vocab,
           "fields": ["id", "title", "rating", "n_ratings", "allergen_mask", "flags(1=veg,2=vegan,4=unparsed)",
                      "main", "style", "ingredient_ids", "url_path"],
           "recipes": recipes}
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False))
    print(f"wrote {out}: {len(recipes)} recipes, {len(vocab)} ingredients, {Path(out).stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
