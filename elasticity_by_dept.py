"""Step 5: price elasticity per department.
Poisson regression with fixed effects (handles weeks with zero sales):
    units ~ log(price) | item-store FE + store-week FE
The log(price) coefficient is the price elasticity.
"""
import time

import duckdb
import pandas as pd
import pyfixest as pf

PANEL = "data/parquet/panel_weekly.parquet"
con = duckdb.connect()
departments = [r[0] for r in con.execute(
    f"SELECT DISTINCT dept_id FROM '{PANEL}' ORDER BY dept_id").fetchall()]

results = []
for dept in departments:
    start = time.time()
    df = con.execute(f"""
        SELECT item_id || '_' || store_id                      AS item_store,
               store_id || '_' || CAST(wm_yr_wk AS VARCHAR)    AS store_week,
               units,
               LN(sell_price)                                  AS log_price
        FROM '{PANEL}'
        WHERE dept_id = ?
    """, [dept]).df()

    fit = pf.fepois(
        "units ~ log_price | item_store + store_week",
        data=df,
        vcov={"CRV1": "item_store"},   # standard errors clustered by item-store
    )
    row = fit.tidy().loc["log_price"]
    results.append({
        "dept_id": dept,
        "elasticity": round(row["Estimate"], 3),
        "ci_low": round(row["2.5%"], 3),
        "ci_high": round(row["97.5%"], 3),
        "rows": len(df),
    })
    print(f"{dept:<12} elasticity {row['Estimate']:6.3f}  ({time.time() - start:.0f}s)")

out = pd.DataFrame(results)
out.to_csv("results/dept_elasticity.csv", index=False)
print("\n", out.to_string(index=False))
con.close()