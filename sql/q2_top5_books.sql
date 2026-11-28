-- 2. Gəlirə görə ən çox satan 5 kitab
-- Gəlir: yalnız completed sifarişlər.
SELECT
    p.product_id,
    p.title,
    p.category,
    SUM(f.quantity) AS books_sold,
    SUM(f.amount)   AS revenue
FROM fact_orders f
JOIN dim_product p ON p.product_id = f.product_id
WHERE f.status = 'completed'
GROUP BY p.product_id, p.title, p.category
ORDER BY revenue DESC
LIMIT 5;