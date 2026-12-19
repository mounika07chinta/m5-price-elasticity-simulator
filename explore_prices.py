"""Key check before modeling: how much do prices vary? (no price variation = no elasticity)"""
import duckdb

con = duckdb.connect()
con.execute("CREATE VIEW sp AS SELECT * FROM 'data/parquet/sell_prices.parquet'")

print("Price variation by category (per item-store, across all weeks):")
con.sql("""
    WITH s AS (
        SELECT store_id, item_id,
               split_part(item_id, '_', 1)           AS category,
               COUNT(DISTINCT sell_price)            AS n_prices,
               MAX(sell_price) / MIN(sell_price) - 1 AS price_range
        FROM sp
        GROUP BY ALL
    )
    SELECT category,
           COUNT(*)                                                  AS item_stores,
           ROUND(AVG(CASE WHEN n_prices > 1 THEN 1.0 ELSE 0 END), 3) AS share_with_any_change,
           MEDIAN(n_prices)                                          AS median_distinct_prices,
           ROUND(MEDIAN(price_range), 3)                             AS median_max_vs_min
    FROM s
    GROUP BY category
    ORDER BY category
""").show()

print("Week-to-week price changes:")
con.sql("""
    WITH x AS (
        SELECT sell_price,
               LAG(sell_price) OVER (PARTITION BY store_id, item_id ORDER BY wm_yr_wk) AS prev_price
        FROM sp
    )
    SELECT COUNT(*) FILTER (WHERE prev_price IS NOT NULL)                  AS week_pairs,
           ROUND(AVG(CASE WHEN sell_price <> prev_price THEN 1.0 ELSE 0 END)
                 FILTER (WHERE prev_price IS NOT NULL), 4)                AS share_weeks_with_change,
           ROUND(MEDIAN(ABS(sell_price / prev_price - 1))
                 FILTER (WHERE sell_price <> prev_price), 3)              AS median_size_of_change
    FROM x
""").show()

con.close()