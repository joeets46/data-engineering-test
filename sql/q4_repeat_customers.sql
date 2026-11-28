-- 4. Müştərilərin neçə faizi 1-dən çox sifariş verib?
-- Sifariş: completed + refunded (cancelled sayılmır).
-- Hesablama: ən azı 1 sayılan sifarişi olan müştərilərə görə. Müştərisi boş sifarişlər daxil deyil.
WITH customer_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS order_count
    FROM fact_orders
    WHERE status IN ('completed', 'refunded')
      AND customer_id IS NOT NULL
    GROUP BY customer_id
)
SELECT
    COUNT(*)                                                             AS customers_with_orders,
    COUNT(*) FILTER (WHERE order_count > 1)                              AS repeat_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE order_count > 1) / COUNT(*), 2) AS repeat_percent
FROM customer_orders;