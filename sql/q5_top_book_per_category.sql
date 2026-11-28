-- 5. Hər kateqoriyada gəlirə görə 1-ci yerdə olan kitab (window function)
-- Gəlir: yalnız completed.
-- RANK(): bərabər gəlirli kitablar olsa, hamısı 1-ci yer alır (hazırda bərabərlik yoxdur).
WITH book_revenue AS (
    SELECT
        p.category,
        p.product_id,
        p.title,
        SUM(f.amount) AS revenue
    FROM fact_orders f
    JOIN dim_product p ON p.product_id = f.product_id
    WHERE f.status = 'completed'
    GROUP BY p.category, p.product_id, p.title
),
ranked AS (
    SELECT
        *,
        RANK() OVER (PARTITION BY category ORDER BY revenue DESC) AS rank_in_category
    FROM book_revenue
)
SELECT category, product_id, title, revenue
FROM ranked
WHERE rank_in_category = 1
ORDER BY revenue DESC;