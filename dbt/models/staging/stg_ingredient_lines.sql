select
    recipe_id::bigint     as recipe_id,
    line_no::int          as line_no,
    raw                   as raw_line,
    qty, qty_max, unit, pack_size, pack_unit,
    nullif(name, '')      as parsed_name,
    optional              as is_optional
from read_parquet('{{ var("silver_path") }}/ingredient_lines.parquet')
