import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------- Alətlər ----------
CATEGORIES = ["Biznes", "Tarix", "Uşaq kitabları", "Texnologiya", "Bədii ədəbiyyat"]
ALIASES = {"usaq kitablari": "Uşaq kitabları", "bedii": "Bədii ədəbiyyat", "it": "Texnologiya"}

letters = str.maketrans({"ə": "e", "ı": "i", "ş": "sh", "ç": "ch", "ğ": "g", "ö": "o", "ü": "u"})

def make_key(text):
    return text.strip().replace("İ", "i").lower().translate(letters)

lookup = {}
for category in CATEGORIES:
    lookup[make_key(category)] = category
lookup.update(ALIASES)

# ---------- Təmizləmə ----------
df = pd.read_csv(ROOT / "data/raw/products.csv", dtype=str)

# 1. Kateqoriyalar
keys = df["category"].map(make_key)
unknown = keys[~keys.isin(lookup)].unique()
if len(unknown) > 0:
    print("⚠️ Tanınmayan kateqoriyalar:", list(unknown))
df["category"] = keys.map(lookup)

# 2. Qiymətlər: "AZN"-i sil, vergülü nöqtə et, rəqəmə çevir
df["price"] = df["price"].str.replace("AZN", "").str.strip().str.replace(",", ".")
df["price"] = pd.to_numeric(df["price"], errors="coerce")

# 3. Boş qiymətləri sifarişlərdəki satış qiyməti ilə doldur
orders = pd.read_csv(ROOT / "data/raw/orders_2026_08_10.csv", dtype=str)
order_prices = orders.groupby("product_id")["unit_price"].first().astype(float)
df["price"] = df["price"].fillna(df["product_id"].map(order_prices))

# ---------- Yoxlama ----------
print("Kitab sayı:", len(df))
print("Boş kateqoriya:", df["category"].isna().sum())
print(df["category"].value_counts())
print("Boş qiymət:", df["price"].isna().sum())
print("Ən ucuz:", df["price"].min(), "| Ən baha:", df["price"].max())
print(df[df["product_id"].isin(["P001", "P045"])])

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
CREATE TABLE IF NOT EXISTS dim_product (
    product_id  TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    category    TEXT,
    price       NUMERIC(10, 2)
);
"""

UPSERT = """
INSERT INTO dim_product (product_id, title, category, price)
VALUES %s
ON CONFLICT (product_id) DO UPDATE SET
    title    = EXCLUDED.title,
    category = EXCLUDED.category,
    price    = EXCLUDED.price;
"""

columns = ["product_id", "title", "category", "price"]
data = df[columns].astype(object).where(df[columns].notna(), None)
rows = data.values.tolist()

with psycopg2.connect(**DB) as conn:
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE)
        execute_values(cur, UPSERT, rows)
        cur.execute("SELECT COUNT(*) FROM dim_product")
        print("Bazada kitab:", cur.fetchone()[0])