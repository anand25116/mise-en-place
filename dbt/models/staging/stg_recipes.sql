select
    recipe_id::bigint                    as recipe_id,
    trim(title)                          as title,
    url,
    category,
    rating::double                       as rating,
    coalesce(rating_count, 0)::int       as rating_count,
    servings::int                        as servings,
    total_time,
    calories::double                     as calories,
    protein_g::double                    as protein_g,
    fat_g::double                        as fat_g,
    carbohydrates_g::double              as carbs_g,
    sodium_mg::double                    as sodium_mg
from read_parquet('{{ var("silver_path") }}/recipes.parquet')
