import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------- Alətlər ----------
TIMESTAMP_FORMATS = ["%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d.%m.%Y %H:%M"]

# Bu faylın məlumatı hansı tarixə aiddir.
# Köhnə fayl yeni məlumatın üstünə yazmasın deyə lazımdır.
SOURCE_DATE = "2026-11-01"

def parse_dates(series, formats):
    result = pd.Series(pd.NaT, index=series.index)
    for fmt in formats:
        result = result.fillna(pd.to_datetime(series, format=fmt, errors="coerce"))
    return result

# ---------- Oxuma ----------
df = pd.read_csv(ROOT / "data/raw/orders_2026_11_01.csv", dtype=str)

# Yoxlama üçün: hansı müştəri və kitab ID-ləri mövcuddur
customer_ids = pd.read_csv(ROOT / "data/raw/customers.csv", dtype=str)["customer_id"]
product_ids = pd.read_csv(ROOT / "data/raw/products.csv", dtype=str)["product_id"]

print("Xam sətir:", len(df))

# ---------- Təmizləmə ----------

# 1. Tam təkrar sətirlər
df = df.drop_duplicates()

# 2. Tiplər
df["order_ts"] = parse_dates(df["order_ts"].str.strip(), TIMESTAMP_FORMATS)
df["status"] = df["status"].str.strip().str.lower()
df["quantity"] = df["quantity"].astype(int)
df["unit_price"] = df["unit_price"].astype(float)

# 3. Səhv sətirləri ayırırıq (silmirik, ayrıca fayla yazırıq)
df["reject_reason"] = None
df.loc[df["quantity"] <= 0, "reject_reason"] = "mənfi və ya sıfır miqdar"
df.loc[~df["product_id"].isin(product_ids), "reject_reason"] = "naməlum məhsul"
df.loc[df["customer_id"].notna() & ~df["customer_id"].isin(customer_ids), "reject_reason"] = "naməlum müştəri"

rejected = df[df["reject_reason"].notna()]
df = df[df["reject_reason"].isna()].drop(columns="reject_reason")

(ROOT / "data/rejected").mkdir(parents=True, exist_ok=True)
rejected.to_csv(ROOT / "data/rejected/rejected_orders_2026_11_01.csv", index=False)

# ---------- Yoxlama ----------
print("Təkrarsız:", len(df) + len(rejected))
print("Ayrılan (rejected):", len(rejected))
print(rejected["reject_reason"].value_counts())
print("Qalan sifariş:", len(df))
print("Unikal order_id:", df["order_id"].nunique())
print("Boş vaxt:", df["order_ts"].isna().sum())
print("Vaxt aralığı:", df["order_ts"].min(), "→", df["order_ts"].max())
print(df["status"].value_counts())
print("Müştərisi boş (saxlanılır):", df["customer_id"].isna().sum())

# ---------- Bazaya yükləmə ----------
import os

import psycopg2
from psycopg2.extras import execute_values

DB = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5434")),
    "dbname": "bookstore",
    "user": "bookstore",
    "password": "bookstore",
}

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS fact_orders (
    order_id     TEXT PRIMARY KEY,
    order_ts     TIMESTAMP NOT NULL,
    customer_id  TEXT REFERENCES dim_customer (customer_id),
    product_id   TEXT NOT NULL REFERENCES dim_product (product_id),
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    unit_price   NUMERIC(10, 2) NOT NULL,
    amount       NUMERIC(12, 2) GENERATED ALWAYS AS (quantity * unit_price) STORED,
    status       TEXT NOT NULL CHECK (status IN ('completed', 'cancelled', 'refunded')),
    source_date  DATE NOT NULL
);
"""

UPSERT = """
INSERT INTO fact_orders (order_id, order_ts, customer_id, product_id, quantity, unit_price, status, source_date)
VALUES %s
ON CONFLICT (order_id) DO UPDATE SET
    order_ts    = EXCLUDED.order_ts,
    customer_id = EXCLUDED.customer_id,
    product_id  = EXCLUDED.product_id,
    quantity    = EXCLUDED.quantity,
    unit_price  = EXCLUDED.unit_price,
    status      = EXCLUDED.status,
    source_date = EXCLUDED.source_date
WHERE fact_orders.source_date <= EXCLUDED.source_date;
"""

df["source_date"] = SOURCE_DATE

columns = ["order_id", "order_ts", "customer_id", "product_id", "quantity", "unit_price", "status", "source_date"]
data = df[columns].astype(object).where(df[columns].notna(), None)
rows = data.values.tolist()

with psycopg2.connect(**DB) as conn:
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE)
        execute_values(cur, UPSERT, rows)
        cur.execute("SELECT COUNT(*) FROM fact_orders")
        print("Bazada sifariş:", cur.fetchone()[0])