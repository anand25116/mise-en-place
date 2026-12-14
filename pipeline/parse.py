"""Silver: split each recipe's ingredient string into lines and parse every line
into quantity, unit and a cleaned ingredient name.

"1 (8 ounce) box elbow macaroni"            -> 1, box, "elbow macaroni"  (pack size 8 ounce)
"2 cups shredded Cheddar cheese"            -> 2, cup, "cheddar cheese"
"1 pound skinless, boneless chicken breast halves - cut into thin strips"
                                            -> 1, pound, "chicken breast"
"""
import argparse
import json
import re
import unicodedata
from pathlib import Path

import pandas as pd

FRAC = {"½": ".5", "⅓": ".333", "⅔": ".667", "¼": ".25", "¾": ".75", "⅛": ".125", "⅜": ".375",
        "⅝": ".625", "⅞": ".875", "⅕": ".2", "⅖": ".4", "⅗": ".6", "⅘": ".8", "⅙": ".167", "⅚": ".833"}
UNITS = {
    "cup": "cup", "cups": "cup", "c": "cup",
    "tablespoon": "tbsp", "tablespoons": "tbsp", "tbsp": "tbsp", "tbs": "tbsp",
    "teaspoon": "tsp", "teaspoons": "tsp", "tsp": "tsp",
    "pound": "lb", "pounds": "lb", "lb": "lb", "lbs": "lb",
    "ounce": "oz", "ounces": "oz", "oz": "oz", "fluid ounce": "fl oz", "fluid ounces": "fl oz",
    "pint": "pint", "pints": "pint", "quart": "quart", "quarts": "quart", "gallon": "gallon",
    "clove": "clove", "cloves": "clove", "can": "can", "cans": "can", "package": "package",
    "packages": "package", "box": "box", "jar": "jar", "jars": "jar", "bottle": "bottle",
    "container": "container", "bag": "bag", "envelope": "envelope", "packet": "packet",
    "slice": "slice", "slices": "slice", "stalk": "stalk", "stalks": "stalk", "sprig": "sprig",
    "sprigs": "sprig", "head": "head", "heads": "head", "bunch": "bunch", "pinch": "pinch",
    "dash": "dash", "dashes": "dash", "drop": "drop", "drops": "drop", "stick": "stick",
    "sticks": "stick", "loaf": "loaf", "piece": "piece", "pieces": "piece", "fillet": "fillet",
    "fillets": "fillet", "sheet": "sheet", "sheets": "sheet", "leaf": "leaf", "leaves": "leaf",
    "gram": "g", "grams": "g", "g": "g", "kilogram": "kg", "kg": "kg", "ml": "ml", "milliliter": "ml",
    "milliliters": "ml", "liter": "l", "liters": "l", "inch": "inch", "square": "square", "squares": "square",
}
# words that describe preparation or size, not the ingredient itself
DESCRIPTORS = set("""
chopped minced diced sliced shredded grated crushed ground fresh freshly finely coarsely thinly
thickly roughly large small medium extra lean boneless skinless peeled seeded pitted cored halved
quartered cubed beaten softened melted room temperature cold warm hot packed lightly firmly
divided optional or to taste frozen thawed drained rinsed cooked uncooked dry dried canned whole
trimmed julienned toasted sifted heaping level more needed as for garnish serving taste about
deveined and hard boiled halves rib ribs cut into bite size pieces strips boned skinned
""".split())
KEEP_DESC = {"ground beef", "ground turkey", "ground pork", "ground chicken", "ground lamb",
             "dried cranberries", "ground cinnamon", "dry mustard", "dried oregano"}
_QTY = re.compile(r"^\s*(\d+(?:\.\d+)?(?:\s+\.\d+)?|\.\d+)(?:\s*(?:-|to)\s*(\d+(?:\.\d+)?|\.\d+))?\s*")
_PACK = re.compile(r"^\(\s*([\d.]+)\s*(ounce|ounces|oz|pound|pounds|gram|grams|fluid ounce|fluid ounces|inch)\s*\)\s*", re.I)
_TRADEMARK = re.compile(r"[®™©]")
_PARENS = re.compile(r"\([^)]*\)")
_OR_SHARED = re.compile(r"^\s*([a-z]+) or [a-z]+ ([a-z][a-z' ]*?)(?=,|$| - )")
_PLANT = re.compile(r"\b(vegetarian|vegan|meatless|plant based|plant-based|veggie)\b")


def norm_text(s: str) -> str:
    for k, v in FRAC.items():
        s = s.replace(k, " " + v)
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"\s+", " ", s).strip()


def to_float(q: str) -> float:
    return sum(float(p) for p in q.split())


def singular(w: str) -> str:
    if w.endswith("leaves"):
        return w[:-6] + "leaf"
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith(("oes", "shes", "ches")):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def clean_name(rest: str) -> str:
    s = _TRADEMARK.sub("", rest).lower()
    s = _PARENS.sub(" ", s)
    # "flour or corn tortillas" -> "flour tortillas", "beef or chicken broth" -> "beef broth"
    s = _OR_SHARED.sub(r"\1 \2", s)
    parts = re.split(r",| - | -- |;| or (?=\w)", s)
    # take the first part that names something; "skinless, boneless chicken breast" -> "boneless chicken breast"
    s = next((p for p in parts if any(w not in DESCRIPTORS for w in re.sub(r"[^a-z' \-]", " ", p).replace("-", " ").split())), parts[0])
    s = re.sub(r"[^a-z' \-]", " ", s)
    name = next((kd for kd in KEEP_DESC if kd in s), None)
    if name is None:
        words = [singular(w) for w in s.replace("-", " ").split() if w not in DESCRIPTORS]
        name = " ".join(words).strip(" '")
    # "vegetarian ground beef" must not become "ground beef"
    if _PLANT.search(s) and not _PLANT.search(name):
        name = "vegetarian " + name
    return name


def parse_line(line: str) -> dict:
    t = norm_text(line)
    out = {"raw": line.strip(), "qty": None, "qty_max": None, "unit": None, "pack_size": None, "pack_unit": None}
    m = _QTY.match(t)
    if m:
        out["qty"] = to_float(m.group(1))
        out["qty_max"] = to_float(m.group(2)) if m.group(2) else None
        t = t[m.end():]
    m = _PACK.match(t)
    if m:
        out["pack_size"], out["pack_unit"] = float(m.group(1)), UNITS.get(m.group(2).lower(), m.group(2).lower())
        t = t[m.end():]
    low = t.lower()
    for u in sorted(UNITS, key=len, reverse=True):
        if low.startswith(u + " ") or low == u:
            out["unit"] = UNITS[u]
            t = t[len(u):]
            break
    out["name"] = clean_name(t)
    out["optional"] = "optional" in line.lower()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bronze", type=Path, default=Path("data/bronze"))
    ap.add_argument("--out", type=Path, default=Path("data/silver"))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    r = pd.read_parquet(a.bronze / "recipes.parquet")
    n0 = len(r)
    r = r.drop_duplicates("url").reset_index(drop=True)
    r["recipe_id"] = r["url"].str.extract(r"/recipe/(\d+)/", expand=False).astype("Int64")
    r = r.dropna(subset=["recipe_id"]).drop_duplicates("recipe_id")
    rows = []
    for rid, s in zip(r.recipe_id, r.ingredients):
        for pos, line in enumerate(x for x in str(s).split(";") if x.strip()):
            d = parse_line(line)
            d["recipe_id"], d["line_no"] = int(rid), pos
            rows.append(d)
    lines = pd.DataFrame(rows)
    recipes = r.drop(columns=["ingredients"])
    recipes.to_parquet(a.out / "recipes.parquet", index=False)
    lines.to_parquet(a.out / "ingredient_lines.parquet", index=False)
    stats = {"bronze_rows": n0, "recipes": len(recipes), "lines": len(lines),
             "lines_with_name": int((lines.name.str.len() > 0).sum()),
             "distinct_names": int(lines.name.nunique())}
    (a.out / "_parse.json").write_text(json.dumps(stats, indent=1))
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
