"""The browser planner (web/planner.js) must produce exactly the plan the Python planner does,
and no plan may ever give someone a dish they cannot eat."""
import json
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "planner"))
from plan import ALLERGENS, Recipe, classify, eligible, plan_shared, random_family  # noqa: E402

DOC = json.loads((ROOT / "web/pool.json").read_text())


def python_pool():
    vocab = DOC["ingredients"]
    out = []
    for r in DOC["recipes"]:
        ings = frozenset(vocab[i] for i in r[8])
        out.append(Recipe(r[0], r[1], r[2], r[3], frozenset(a for i, a in enumerate(ALLERGENS) if r[4] >> i & 1),
                          bool(r[5] & 1), bool(r[5] & 2), bool(r[5] & 4), ings, r[6], r[7]))
    return out


def families(n=60, seed=7):
    rng = random.Random(seed)
    fams = [random_family(rng) for _ in range(n)]
    fams.append([{"diet": "vegan", "allergies": ["soy"]}, {"diet": "omnivore", "allergies": ["wheat"]}])
    fams.append([{"diet": "vegetarian", "allergies": ["milk"]}] * 5)
    return fams


def js_plans(fams, reuse=True):
    script = """
    const P = require(process.argv[1]); const doc = require(process.argv[2]);
    const pool = P.load(doc); const fams = JSON.parse(require('fs').readFileSync(0, 'utf8'));
    const out = fams.map(f => P.planShared(f.map(m => ({diet: m.diet, mask: P.maskOf(m.allergies, doc.allergens)})), pool, {reuse: %s}));
    process.stdout.write(JSON.stringify(out.map(p => p.week.map(d => d.map(x => [x.id, x.for])))));
    """ % ("true" if reuse else "false")
    res = subprocess.run(["node", "-e", script, str(ROOT / "web/planner.js"), str(ROOT / "web/pool.json")],
                         input=json.dumps(fams), capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def test_js_matches_python():
    pool, fams = python_pool(), families()
    for reuse in (True, False):
        js = js_plans(fams, reuse)
        for fam, jw in zip(fams, js):
            pw = [[[x["id"], x["for"]] for x in night] for night in plan_shared(fam, pool, reuse=reuse)["week"]]
            assert pw == jw, fam


def test_nobody_gets_a_dish_they_cannot_eat():
    pool, by_id = python_pool(), None
    by_id = {r.id: r for r in pool}
    for fam in families(200, seed=11):
        for night in plan_shared(fam, pool)["week"]:
            fed = set()
            for dish in night:
                for i in dish["for"]:
                    assert eligible(fam[i], by_id[dish["id"]]), (fam[i], dish)
                    fed.add(i)
            assert fed == set(range(len(fam))), "someone went without dinner"


def test_classify():
    assert classify("Chicken Tikka Masala", frozenset({"chicken thigh"})) == ("chicken", "")
    assert classify("Vegetarian Chili", frozenset({"kidney bean", "onion"})) == ("bean", "chili")
