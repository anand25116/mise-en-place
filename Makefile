SRC_URL := https://huggingface.co/datasets/Shengtao/recipe/resolve/main/recipe.csv
DBT := cd dbt && dbt
export DBT_SEND_ANONYMOUS_USAGE_STATS := false

.PHONY: all download bronze silver gold plan web report test clean

all: gold plan web report

data/raw/recipe.csv:
	mkdir -p data/raw
	curl -fsSL -o $@ $(SRC_URL)

download: data/raw/recipe.csv

bronze: download            ## raw CSV -> parquet, untouched, with a checksum
	python pipeline/ingest.py --src data/raw/recipe.csv

silver: bronze              ## parse every ingredient line
	python pipeline/parse.py

gold: silver                ## dbt models + every data test; fails the run if a test fails
	$(DBT) build --profiles-dir .

plan:                       ## simulate 500 families
	python planner/plan.py 500

web:                        ## recipe pool for the browser planner
	python planner/export_web.py

report:                     ## numbers for the project page
	python pipeline/report.py

test:
	python -m pytest -q tests

clean:
	rm -rf data dbt/target dbt/logs
