"""Collect the numbers the project page shows into reports/pipeline.json."""
import json
import statistics as st
from pathlib import Path

import duckdb
import pandas as pd

EXAMPLES = [  # raw lines shown before and after parsing on the page
    "2 (8 ounce) packages cream cheese, softened",
    "1 ½ pounds skinless, boneless chicken breast halves - cut into cubes",
    "3 tablespoons margarine or butter",
    "1 (14 ounce) package vegetarian ground beef substitute",
    "2 cups oil (peanut or sesame), for frying",
    "1 pinch salt and ground black pepper to taste",
]


def main():
    out = {"load": json.loads(Path("data/bronze/_load.json").read_text()),
           "parse": json.loads(Path("data/silver/_parse.json").read_text())}
    con = duckdb.connect("data/warehouse.duckdb", read_only=True)
    q = lambda s: con.sql(s).fetchall()  # noqa: E731
    out["gold"] = dict(zip(["recipes", "dinners", "vegetarian", "vegan", "unparsed"], q(
        "select count(*), sum(is_dinner::int), sum(is_vegetarian::int), sum(is_vegan::int), sum(has_unparsed_line::int) from dim_recipe")[0]))
    out["gold"]["ingredients"] = q("select count(*) from dim_ingredient")[0][0]
    out["gold"]["lines"] = q("select count(*) from fact_recipe_ingredient")[0][0]
    out["safe_by_allergen"] = dict(q("select allergen, sum(is_safe::int) from recipe_allergen_safety group by 1 order by 2"))
    out["rules"] = q("select count(*) from tag_rules")[0][0]
    out["golden_rows"] = q("select count(*) from golden_ingredients")[0][0]

    from parse import parse_line  # same directory
    out["examples"] = []
    for raw in EXAMPLES:
        p = parse_line(raw)
        tags = q(f"""select list_sort(list_distinct(list(tag))) from tag_rules
                     where regexp_matches(lower('{raw.replace("'", "''")}') || ' | ' || '{p['name']}', pattern)
                       and not regexp_matches(lower('{raw.replace("'", "''")}') || ' | ' || '{p['name']}', exclude_pattern)""")[0][0]
        out["examples"].append({"raw": raw, "qty": p["qty"], "unit": p["unit"], "pack": [p["pack_size"], p["pack_unit"]],
                                "name": p["name"], "tags": tags or []})

    rr = json.loads(Path("dbt/target/run_results.json").read_text())
    tests = []
    for r in rr["results"]:
        if r["unique_id"].startswith("test."):
            tests.append({"name": r["unique_id"].split(".")[2], "status": r["status"], "failures": r.get("failures")})
    out["tests"] = tests
    out["bugs_caught"] = json.loads(Path("reports/bugs_caught.json").read_text())

    sim = json.loads(Path("reports/simulation.json").read_text())
    med = lambda k, rows=sim: st.median(r[k] for r in rows)  # noqa: E731
    out["simulation"] = {
        "families": len(sim),
        "median": {k: med(k) for k in ["shared_groceries", "no_reuse_groceries", "separate_groceries", "shared_dishes", "separate_dishes"]},
        "by_size": {n: {k: med(k, [r for r in sim if r["size"] == n]) for k in ["shared_groceries", "no_reuse_groceries", "separate_groceries", "shared_dishes", "separate_dishes"]}
                    | {"families": sum(r["size"] == n for r in sim)} for n in sorted({r["size"] for r in sim})},
        "one_dish_every_night": sum(r["shared_nights"] == 7 for r in sim) / len(sim),
    }
    Path("reports/pipeline.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: out[k] for k in ["gold", "safe_by_allergen", "simulation"]}, indent=1))
    for e in out["examples"]:
        print(e)


if __name__ == "__main__":
    main()
