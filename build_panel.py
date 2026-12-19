"""Build the modeling table: one row per item x store x week, with units, price and calendar flags."""
import time

import duckdb

con = duckdb.connect()
con.execute("CREATE VIEW sales AS SELECT * FROM 'data/parquet/sales_long.parquet'")
con.execute("CREATE VIEW cal   AS SELECT * FROM 'data/parquet/calendar.parquet'")
con.execute("CREATE VIEW sp    AS SELECT * FROM 'data/parquet/sell_prices.parquet'")

start = time.time()
con.execute("""
    COPY (
        WITH daily AS (
            SELECT s.item_id, s.dept_id, s.cat_id, s.store_id, s.state_id,
                   c.wm_yr_wk, c.date, s.units,
                   -- SNAP (food stamp) days differ by state
                   CASE s.state_id WHEN 'CA' THEN c.snap_CA
                                   WHEN 'TX' THEN c.snap_TX
                                   ELSE c.snap_WI END              AS snap,
                   CASE WHEN c.event_name_1 IS NOT NULL THEN 1 ELSE 0 END AS is_event
            FROM sales s
            JOIN cal c USING (d)
        ),
        weekly AS (
            SELECT item_id, dept_id, cat_id, store_id, state_id, wm_yr_wk,
                   MIN(date)     AS week_start,
                   COUNT(*)      AS n_days,
                   SUM(units)    AS units,
                   SUM(snap)     AS snap_days,
                   SUM(is_event) AS event_days
            FROM daily
            GROUP BY ALL
        )
        SELECT w.* EXCLUDE (n_days),
               p.sell_price,
               w.units * p.sell_price AS revenue
        FROM weekly w
        JOIN sp p USING (store_id, item_id, wm_yr_wk)   -- weeks before launch have no price: dropped
        WHERE w.n_days = 7                               -- keep full weeks only
    )
    TO 'data/parquet/panel_weekly.parquet' (FORMAT parquet, COMPRESSION zstd)
""")
print(f"Panel built in {time.time() - start:.1f}s\n")

con.execute("CREATE VIEW panel AS SELECT * FROM 'data/parquet/panel_weekly.parquet'")

print("Panel overview:")
con.sql("""
    SELECT COUNT(*)                                   AS rows,
           COUNT(DISTINCT item_id || store_id)        AS item_stores,
           COUNT(DISTINCT wm_yr_wk)                   AS weeks,
           MIN(week_start)                            AS first_week,
           MAX(week_start)                            AS last_week,
           ROUND(AVG(CASE WHEN units = 0 THEN 1.0 ELSE 0 END), 3) AS share_zero_sales_weeks
    FROM panel
""").show()

print("By category:")
con.sql("""
    SELECT cat_id,
           COUNT(*)                                   AS rows,
           MEDIAN(units)                              AS median_weekly_units,
           ROUND(MEDIAN(sell_price), 2)               AS median_price,
           ROUND(SUM(revenue) / 1e6, 1)               AS revenue_millions
    FROM panel
    GROUP BY cat_id
    ORDER BY cat_id
""").show()

con.close()