import os
import sys

import psycopg2

DB = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5434")),
    "dbname": "bookstore",
    "user": "bookstore",
    "password": "bookstore",
}

# Hər yoxlama: (ad, səviyyə, SQL). SQL problemli sətirlərin sayını qaytarır.
# ERROR   -> 0 olmalıdır, əks halda skript xəta ilə bitir.
# WARNING -> bilinən və qəbul edilmiş haldır, sadəcə sayı göstərilir.
CHECKS = [
    ("Sifariş cədvəli boşdur", "ERROR",
     "SELECT CASE WHEN COUNT(*) = 0 THEN 1 ELSE 0 END FROM fact_orders"),
    ("Təkrar order_id", "ERROR",
     "SELECT COUNT(*) FROM (SELECT order_id FROM fact_orders GROUP BY order_id HAVING COUNT(*) > 1) t"),
    ("Mənfi və ya sıfır miqdar", "ERROR",
     "SELECT COUNT(*) FROM fact_orders WHERE quantity <= 0"),
    ("Naməlum məhsul", "ERROR",
     "SELECT COUNT(*) FROM fact_orders f LEFT JOIN dim_product p ON p.product_id = f.product_id "
     "WHERE p.product_id IS NULL"),
    ("Naməlum müştəri", "ERROR",
     "SELECT COUNT(*) FROM fact_orders f LEFT JOIN dim_customer c ON c.customer_id = f.customer_id "
     "WHERE f.customer_id IS NOT NULL AND c.customer_id IS NULL"),
    ("Naməlum status", "ERROR",
     "SELECT COUNT(*) FROM fact_orders WHERE status NOT IN ('completed', 'cancelled', 'refunded')"),
    ("Sifarişdə boş vacib sahə", "ERROR",
     "SELECT COUNT(*) FROM fact_orders "
     "WHERE order_ts IS NULL OR product_id IS NULL OR unit_price IS NULL OR status IS NULL"),
    ("Müştərinin şəhəri boşdur", "ERROR",
     "SELECT COUNT(*) FROM dim_customer WHERE city IS NULL"),
    ("Kitabın kateqoriyası boşdur", "ERROR",
     "SELECT COUNT(*) FROM dim_product WHERE category IS NULL"),
    ("Kitabın qiyməti boş və ya mənfidir", "ERROR",
     "SELECT COUNT(*) FROM dim_product WHERE price IS NULL OR price <= 0"),
    ("Müştərisi boş sifariş", "WARNING",
     "SELECT COUNT(*) FROM fact_orders WHERE customer_id IS NULL"),
    ("Satış qiyməti kataloq qiymətindən fərqlidir", "WARNING",
     "SELECT COUNT(*) FROM fact_orders f JOIN dim_product p ON p.product_id = f.product_id "
     "WHERE f.unit_price <> p.price"),
    ("Sifariş müştərinin qeydiyyatından əvvəldir", "WARNING",
     "SELECT COUNT(*) FROM fact_orders f JOIN dim_customer c ON c.customer_id = f.customer_id "
     "WHERE f.order_ts < c.signup_date"),
]

errors = 0

with psycopg2.connect(**DB) as conn:
    with conn.cursor() as cur:
        for name, level, sql in CHECKS:
            cur.execute(sql)
            count = cur.fetchone()[0]

            if count == 0:
                result = "OK"
            elif level == "WARNING":
                result = "XƏBƏRDARLIQ"
            else:
                result = "XƏTA"
                errors += 1

            print(f"{result:<12} {name}: {count}")

print()
if errors > 0:
    print(f"{errors} vacib yoxlama uğursuz oldu.")
    sys.exit(1)

print("Bütün vacib yoxlamalar keçdi.")