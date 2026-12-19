"""Convert the M5 CSV files to Parquet with DuckDB.
The sales file is reshaped from wide (one column per day) to long (one row per item-store-day).
"""
from pathlib import Path
import time

import duckdb

RAW = Path("data/raw").as_posix()
OUT = Path("data/parquet")
OUT.mkdir(parents=True, exist_ok=True)
OUT = OUT.as_posix()

con = duckdb.connect()


def run(label, sql):
    start = time.time()
    con.execute(sql)
    print(f"{label:<12} converted in {time.time() - start:.1f}s")


run("calendar", f"""
    COPY (SELECT * FROM read_csv('{RAW}/calendar.csv'))
    TO '{OUT}/calendar.parquet' (FORMAT parquet)
""")

run("sell_prices", f"""
    COPY (SELECT * FROM read_csv('{RAW}/sell_prices.csv'))
    TO '{OUT}/sell_prices.parquet' (FORMAT parquet)
""")

# Wide -> long: d_1 ... d_1941 become rows (column 'd') with their unit sales (column 'units')
run("sales", f"""
    COPY (
        UNPIVOT (SELECT * FROM read_csv('{RAW}/sales_train_evaluation.csv'))
        ON COLUMNS(* EXCLUDE (id, item_id, dept_id, cat_id, store_id, state_id))
        INTO NAME d VALUE units
    )
    TO '{OUT}/sales_long.parquet' (FORMAT parquet, COMPRESSION zstd)
""")

print("\nRow counts:")
for name in ["calendar", "sell_prices", "sales_long"]:
    rows = con.execute(f"SELECT COUNT(*) FROM '{OUT}/{name}.parquet'").fetchone()[0]
    print(f"  {name:<12} {rows:>12,}")

con.close()