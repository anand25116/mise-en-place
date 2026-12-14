"""Plan a week of dinners for a family, and compare with planning each person separately.

The same algorithm is ported to JavaScript for the project page (web/planner.js);
tests/test_planner.py checks both give the same plan.
"""
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

ALLERGENS = ["milk", "egg", "fish", "shellfish", "tree_nut", "peanut", "wheat", "soy", "sesame"]
POOL_SIZE = 2000
# the most-rated recipes are mostly meat, so reserve room for vegetarian and vegan dinners
POOL_SHARE = {"vegan": 250, "vegetarian": 450}
MAX_SAME = 2  # at most two nights a week with the same main ingredient, or the same kind of dish
# main ingredient: first match in the title, else in the ingredient list
MAINS = ["chicken", "turkey", "beef", "steak", "pork", "ham", "sausage", "bacon", "lamb", "shrimp", "salmon", "tuna",
         "crab", "scallop", "fish", "tofu", "lentil", "chickpea", "garbanzo bean", "black bean", "bean", "egg", "cheese",
         "mushroom", "potato", "pasta", "rice"]
STYLES = ["soup", "chili", "stew", "curry", "lasagna", "taco", "enchilada", "burrito", "casserole", "pasta", "spaghetti",
          "salad", "pizza", "burger", "sandwich", "macaroni", "mac and cheese", "noodle", "stir fry", "kabob", "pie", "chowder", "fried rice", "quesadilla"]



@dataclass
class Recipe:
    id: int
    title: str
    rating: float
    n_ratings: int
    allergens: frozenset
    vegetarian: bool
    vegan: bool
    unparsed: bool
    ingredients: frozenset = field(default_factory=frozenset)
    main: str = ""
    style: str = ""


def first_word(words, text):
    text = " " + text.lower().replace("-", " ") + " "
    for w in words:
        if f" {w} " in text or f" {w}s " in text or f" {w}es " in text:
            return w
    return ""


def classify(title, ingredients):
    main = first_word(MAINS, title) or next((m for m in MAINS for i in sorted(ingredients) if first_word([m], i)), "")
    return main, first_word(STYLES, title)


def load_pool(db="data/warehouse.duckdb", size=POOL_SIZE):
    con = duckdb.connect(db, read_only=True)
    staples = {r[0] for r in con.sql("select ingredient from pantry_staples").fetchall()}
    rows = con.sql(f"""
        select recipe_id, title, rating, rating_count, allergens, is_vegetarian, is_vegan, has_unparsed_line
        from dim_recipe
        where is_dinner and rating >= 4 and rating_count >= 10 and calories >= 250
        order by rating_count desc, recipe_id""").fetchall()
    ids = [r[0] for r in rows]  # all candidates; trimmed to `size` after the ingredient check
    ing = {}
    for rid, name in con.sql(f"""select recipe_id, ingredient from fact_recipe_ingredient
                                 where recipe_id in ({','.join(map(str, ids))}) and ingredient is not null
                                   and not is_optional""").fetchall():
        if name not in staples:
            ing.setdefault(rid, set()).add(name)
    pool = []
    for r in rows:
        ings = frozenset(ing.get(r[0], ()))
        pool.append(Recipe(r[0], r[1], r[2], r[3], frozenset(r[4]), r[5], r[6], r[7], ings, *classify(r[1], ings)))
    # a dinner has at least 4 things to buy beyond pantry staples
    pool = [r for r in pool if len(r.ingredients) >= 4]
    vegan = [r for r in pool if r.vegan][:POOL_SHARE["vegan"]]
    veg = [r for r in pool if r.vegetarian and not r.vegan][:POOL_SHARE["vegetarian"]]
    rest = [r for r in pool if not r.vegetarian][:size - len(vegan) - len(veg)]
    return sorted(vegan + veg + rest, key=lambda r: (-r.n_ratings, r.id))


def eligible(m, r: Recipe) -> bool:
    if m["allergies"] and (r.unparsed or r.allergens & set(m["allergies"])):
        return False
    if m["diet"] == "vegan":
        return r.vegan
    if m["diet"] == "vegetarian":
        return r.vegetarian
    return True


def popularity(r: Recipe) -> float:
    return r.rating + math.log10(r.n_ratings)


def plan_shared(family, pool, days=7, reuse=True):
    """Each night: cook the fewest dishes that feed everyone, preferring dishes that
    reuse groceries already on the list."""
    bought, used, week = set(), set(), []
    n_main, n_style = {}, {}
    elig = [[r for r in pool if eligible(m, r)] for m in family]
    for _ in range(days):
        left, dishes = set(range(len(family))), []
        while left:
            best, best_s = None, None
            for r in pool:
                if r.id in used:
                    continue
                if (r.main and n_main.get(r.main, 0) >= MAX_SAME) or (r.style and n_style.get(r.style, 0) >= MAX_SAME):
                    continue
                cov = {i for i in left if eligible(family[i], r)}
                if not cov:
                    continue
                s = len(cov) * 100 + popularity(r)
                if reuse:
                    s += 3 * len(r.ingredients & bought) - len(r.ingredients - bought)
                if best_s is None or s > best_s:
                    best, best_s, best_cov = r, s, cov
            if best is None:  # nothing left that this person can eat
                break
            dishes.append({"id": best.id, "title": best.title, "for": sorted(best_cov)})
            used.add(best.id)
            if best.main:
                n_main[best.main] = n_main.get(best.main, 0) + 1
            if best.style:
                n_style[best.style] = n_style.get(best.style, 0) + 1
            bought |= best.ingredients
            left -= best_cov
        week.append(dishes)
    return {"week": week, "groceries": sorted(bought), "n_groceries": len(bought),
            "dishes_per_night": sum(len(d) for d in week) / days,
            "shared_nights": sum(1 for d in week if len(d) == 1),
            "pool_per_person": [len(e) for e in elig]}


def plan_separate(family, pool, days=7, seed=0):
    """Baseline: each person picks their own week from the popular recipes they can eat,
    with no coordination. Same dish on the same night is only cooked once."""
    rng = random.Random(seed)
    picks = []
    for m in family:
        opts = sorted((r for r in pool if eligible(m, r)), key=lambda r: (-popularity(r), r.id))[:150]
        picks.append(rng.sample(opts, min(days, len(opts))))
    bought, dishes = set(), 0
    for d in range(days):
        tonight = {p[d].id: p[d] for p in picks if d < len(p)}
        dishes += len(tonight)
        for r in tonight.values():
            bought |= r.ingredients
    return {"n_groceries": len(bought), "dishes_per_night": dishes / days}


def random_family(rng):
    fam = []
    for _ in range(rng.randint(2, 5)):
        diet = rng.choices(["omnivore", "vegetarian", "vegan"], [80, 15, 5])[0]
        allergies = [rng.choice(ALLERGENS)] if rng.random() < 0.3 else []
        fam.append({"diet": diet, "allergies": allergies})
    return fam


def simulate(pool, n=500, seed=42):
    rng = random.Random(seed)
    out = []
    for k in range(n):
        fam = random_family(rng)
        sh, se = plan_shared(fam, pool), plan_separate(fam, pool, seed=k)
        nr = plan_shared(fam, pool, reuse=False)
        out.append({"size": len(fam), "vegans": sum(m["diet"] == "vegan" for m in fam),
                    "vegetarians": sum(m["diet"] == "vegetarian" for m in fam),
                    "allergies": sum(bool(m["allergies"]) for m in fam),
                    "shared_groceries": sh["n_groceries"], "no_reuse_groceries": nr["n_groceries"], "separate_groceries": se["n_groceries"],
                    "shared_dishes": round(sh["dishes_per_night"], 2), "separate_dishes": round(se["dishes_per_night"], 2),
                    "shared_nights": sh["shared_nights"]})
    return out


if __name__ == "__main__":
    import sys, time
    pool = load_pool()
    t = time.time()
    fam = [{"diet": "omnivore", "allergies": []}, {"diet": "vegetarian", "allergies": ["peanut"]},
           {"diet": "omnivore", "allergies": ["milk"]}]
    p = plan_shared(fam, pool)
    print(json.dumps(p["week"], indent=0)[:1500]); print(p["n_groceries"], p["dishes_per_night"], plan_separate(fam, pool), time.time() - t)
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    sim = simulate(pool, n)
    Path("reports").mkdir(exist_ok=True)
    json.dump(sim, open("reports/simulation.json", "w"))
    import statistics as st
    print("median groceries shared", st.median(s["shared_groceries"] for s in sim), "separate", st.median(s["separate_groceries"] for s in sim))
    print("median groceries no-reuse", st.median(s["no_reuse_groceries"] for s in sim))
    print("median dishes/night shared", st.median(s["shared_dishes"] for s in sim), "separate", st.median(s["separate_dishes"] for s in sim))
