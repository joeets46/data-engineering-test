import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------- Alətlər ----------
CITIES = ["Bakı", "Sumqayıt", "Gəncə", "Şəki", "Lənkəran"]
ALIASES = {"baku": "Bakı", "ganja": "Gəncə", "sumgait": "Sumqayıt"}

letters = str.maketrans({"ə": "e", "ı": "i", "ş": "sh", "ç": "ch", "ğ": "g", "ö": "o", "ü": "u"})

def make_key(text):
    return text.strip().lower().translate(letters)

lookup = {}
for city in CITIES:
    lookup[make_key(city)] = city
lookup.update(ALIASES)

DATE_FORMATS = ["%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"]

def parse_dates(series, formats):
    result = pd.Series(pd.NaT, index=series.index)
    for fmt in formats:
        result = result.fillna(pd.to_datetime(series, format=fmt, errors="coerce"))
    return result

# ---------- Təmizləmə ----------
df = pd.read_csv(ROOT / "data/raw/customers.csv", dtype=str)

# 1. Adlar və təkrarlar
df["full_name"] = df["full_name"].str.title()
df = df.drop_duplicates(subset="customer_id")

# 2. Şəhərlər
keys = df["city"].map(make_key)
unknown = keys[~keys.isin(lookup)].unique()
if len(unknown) > 0:
    print("⚠️ Tanınmayan şəhərlər:", list(unknown))
df["city"] = keys.map(lookup)

# 3. Tarixlər
df["signup_date"] = parse_dates(df["signup_date"].str.strip(), DATE_FORMATS)

# ---------- Yoxlama ----------
print("Müştəri sayı:", len(df))
print("Boş şəhər:", df["city"].isna().sum())
print(df["city"].value_counts())
print("Boş tarix:", df["signup_date"].isna().sum())
print("Ən erkən:", df["signup_date"].min(), "| Ən gec:", df["signup_date"].max())
print(df.head(10))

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
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id  TEXT PRIMARY KEY,
    full_name    TEXT NOT NULL,
    city         TEXT,
    signup_date  DATE,
    email        TEXT
);
"""

UPSERT = """
INSERT INTO dim_customer (customer_id, full_name, city, signup_date, email)
VALUES %s
ON CONFLICT (customer_id) DO UPDATE SET
    full_name   = EXCLUDED.full_name,
    city        = EXCLUDED.city,
    signup_date = EXCLUDED.signup_date,
    email       = EXCLUDED.email;
"""

columns = ["customer_id", "full_name", "city", "signup_date", "email"]
data = df[columns].astype(object).where(df[columns].notna(), None)
rows = data.values.tolist()

with psycopg2.connect(**DB) as conn:
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE)
        execute_values(cur, UPSERT, rows)
        cur.execute("SELECT COUNT(*) FROM dim_customer")
        print("Bazada müştəri:", cur.fetchone()[0])