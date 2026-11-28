FROM python:3.13-slim

WORKDIR /app

# Python çıxışı gecikmədən loglarda görünsün
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Skriptlər düzgün sıra ilə işləyir. Biri xəta versə, növbətilər işləmir (&&).
CMD ["sh", "-c", "python scripts/customers_cleaning.py && python scripts/products_cleaning.py && python scripts/orders_2026_08_10_cleaning.py && python bonus/orders_2026_11_01_cleaning.py && python bonus/quality_checks.py"]