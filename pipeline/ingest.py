"""Bronze: land the raw recipe CSV as parquet, untouched, with load metadata."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import pandas as pd

URL = "https://huggingface.co/datasets/Shengtao/recipe/resolve/main/recipe.csv"
KEEP = ["title", "url", "category", "rating", "rating_count", "ingredients", "servings",
        "total_time", "calories", "protein_g", "fat_g", "carbohydrates_g", "sodium_mg"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, required=True, help="downloaded recipe.csv")
    ap.add_argument("--out", type=Path, default=Path("data/bronze"))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    raw = a.src.read_bytes()
    df = pd.read_csv(a.src, usecols=KEEP)
    df.insert(0, "source_row", range(len(df)))
    df.to_parquet(a.out / "recipes.parquet", index=False)
    meta = {"source": URL, "sha256": hashlib.sha256(raw).hexdigest(), "rows": len(df),
            "loaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    (a.out / "_load.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
