-- 3. Hər şəhər üzrə gəlir və müştəri sayı
-- Gəlir: yalnız completed.
-- Müştəri sayı: ən azı 1 completed və ya refunded sifarişi olan müştərilər.
-- customer_id boş olan sifarişlər heç bir şəhərə aid edilə bilmir, ona görə burada yoxdur.
SELECT
    c.city,
    SUM(f.amount) FILTER (WHERE f.status = 'completed')                                AS revenue,
    COUNT(DISTINCT f.customer_id) FILTER (WHERE f.status IN ('completed', 'refunded')) AS customer_count
FROM fact_orders f
JOIN dim_customer c ON c.customer_id = f.customer_id
GROUP BY c.city
ORDER BY revenue DESC;