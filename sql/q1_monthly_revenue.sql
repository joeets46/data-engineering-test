-- 1. Hər ay üzrə ümumi gəlir və sifariş sayı
-- Gəlir: yalnız completed (refunded pulu geri verilib, cancelled heç alınmayıb).
-- Sifariş sayı: completed + refunded (cancelled sayılmır).
SELECT
    TO_CHAR(DATE_TRUNC('month', order_ts), 'YYYY-MM')               AS month,
    SUM(amount) FILTER (WHERE status = 'completed')                 AS revenue,
    COUNT(*)    FILTER (WHERE status IN ('completed', 'refunded'))  AS order_count
FROM fact_orders
GROUP BY 1
ORDER BY 1;