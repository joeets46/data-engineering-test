# Kitab mağazası: data pipeline

Kiçik onlayn kitab mağazasının "çirkli" CSV satış məlumatlarını Python ilə təmizləyən, PostgreSQL-ə yükləyən və analitik suallara SQL ilə cavab verən sadə pipeline. Əsas tapşırıqdan əlavə, 3 bonusun hamısı edilib: inkremental yükləmə, keyfiyyət yoxlamaları və Docker.

---

## Layihənin strukturu

```
data-engineering-test/
├── data/
│   ├── raw/                               # xam CSV faylları (tapşırıqdan)
│   └── rejected/                          # yüklənməyən sətirlər (skriptlər özü yaradır)
├── scripts/                               # ƏSAS TAPŞIRIQ
│   ├── customers_cleaning.py              # customers.csv         -> dim_customer
│   ├── products_cleaning.py               # products.csv          -> dim_product
│   └── orders_2026_08_10_cleaning.py      # orders_2026_08_10.csv -> fact_orders
├── bonus/                                 # BONUS
│   ├── orders_2026_11_01_cleaning.py      # inkremental yükləmə
│   └── quality_checks.py                  # keyfiyyət yoxlamaları
├── sql/
│   ├── q1_monthly_revenue.sql
│   ├── q2_top5_books.sql
│   ├── q3_city_revenue.sql
│   ├── q4_repeat_customers.sql
│   └── q5_top_book_per_category.sql
├── Dockerfile                             # BONUS: Python konteyneri
├── docker-compose.yml                     # PostgreSQL 16 + pipeline
├── requirements.txt
└── README.md
```

Hər `raw` faylı üçün bir skript var. Hər skript öz faylını oxuyur, təmizləyir və öz cədvəlinə yükləyir. `Dockerfile` bonusa aiddir, amma `docker compose` onu layihənin kökündə axtardığı üçün orada qalıb.

---

## İşə salma

### Yol 1: Docker ilə, bir əmrlə (bonus)

**Lazım olan:** Docker Desktop.

```bash
docker compose up --build
```

Nə baş verir:
1. `db` (PostgreSQL 16) qalxır. `healthcheck` bazanın hazır olduğunu yoxlayır.
2. Baza hazır olanda `pipeline` konteyneri 5 skripti sıra ilə işə salır: customers → products → orders 08_10 → orders 11_01 → keyfiyyət yoxlamaları.
3. Sonda `Bütün vacib yoxlamalar keçdi.` və `pipeline-1 exited with code 0` görünür.

`docker compose up` terminalı açıq saxlayır, çünki baza işləməyə davam edir. Ctrl+C hər iki konteyneri dayandırır. Bazanın açıq qalması və terminalın özü qayıtması üçün belə də işə salmaq olar:

```bash
docker compose up --build pipeline
```

### Yol 2: Python ilə, kompüterdə

**Lazım olanlar:** Docker Desktop (yalnız baza üçün), Python 3.11+.

```bash
python -m pip install -r requirements.txt
docker compose up -d db
```

Sonra bu sıra ilə:

```bash
python scripts/customers_cleaning.py
python scripts/products_cleaning.py
python scripts/orders_2026_08_10_cleaning.py
python bonus/orders_2026_11_01_cleaning.py
python bonus/quality_checks.py
```

Sıra vacibdir: `fact_orders` cədvəli `dim_customer` və `dim_product`-a xarici açarla bağlıdır. Orders skripti birinci işə salınsa, `relation "dim_customer" does not exist` xətası verir.

Baza `localhost:5434` ünvanındadır (istifadəçi, şifrə və baza adı: `bookstore`). Bu, yalnız lokal test üçündür. Skriptlər ünvanı `DB_HOST` və `DB_PORT` mühit dəyişənlərindən oxuyur. Onlar verilməyəndə `localhost:5434` istifadə olunur, Docker-də isə `db:5432`.

Skriptlər istənilən qovluqdan işə salına bilər, çünki fayl yolları skriptin öz yerinə görə hesablanır (`ROOT = Path(__file__).resolve().parent.parent`).

### SQL sualları

```bash
docker compose exec db psql -U bookstore -d bookstore -f /sql/q1_monthly_revenue.sql
```

`sql` qovluğu konteynerə `/sql` kimi qoşulub. Digər sorğular üçün fayl adını dəyişin.

### Təkrar işə salma

Skriptləri istənilən qədər təkrar işə salmaq olar, nəticə eyni qalır: 320 müştəri, 60 kitab, 2417 sifariş. Köhnə orders faylı noyabr faylından sonra yenidən işə salınsa belə, nəticə dəyişmir (aşağıda Bonuslar bölməsinə baxın). Yükləmə `INSERT ... ON CONFLICT ... DO UPDATE` (upsert) ilə edilir: ID bazada yoxdursa əlavə olunur, varsa mövcud sətir yenilənir. Ona görə məlumat ikiləşmir.

---

## Model

Ulduz sxemi (star schema): bir fakt cədvəli, iki ölçü cədvəli.

```
  dim_customer                                  dim_product
  ------------                                  -----------
  customer_id (PK) <---+                  +---> product_id (PK)
  full_name            |                  |     title
  city                 |   fact_orders    |     category
  signup_date          |   -----------    |     price
  email                |   order_id (PK)  |
                       +-- customer_id    |
                           product_id ----+
                           order_ts
                           quantity
                           unit_price
                           amount  (= quantity * unit_price)
                           status
                           source_date
```

| Cədvəl | Nə saxlayır | Sətir |
|---|---|---|
| `fact_orders` | hər sifariş bir sətirdir (hadisə) | 2417 |
| `dim_customer` | kim aldı: ad, şəhər, qeydiyyat tarixi, mail | 320 |
| `dim_product` | nə alındı: ad, kateqoriya, qiymət | 60 |

**Niyə belə?**
- Müştəri və kitab məlumatı **bir dəfə** saxlanılır, hər sifarişdə təkrarlanmır.
- Analitik suallar sadələşir: "şəhər üzrə gəlir" = `fact_orders` + `dim_customer`, "kateqoriya üzrə" = `fact_orders` + `dim_product`.

**Bazanın özündəki qoruyucular:**
- `PRIMARY KEY`: hər ID unikaldır, upsert də buna əsaslanır.
- `REFERENCES` (xarici açar): kataloqda olmayan kitab, məsələn `P999`, `fact_orders`-a düşə bilməz. `customer_id` boş ola bilər (aşağıda O5-ə baxın), `product_id` isə yox.
- `CHECK (quantity > 0)` və `CHECK (status IN ('completed', 'cancelled', 'refunded'))`.
- `amount` sütununu baza özü hesablayır (`GENERATED ALWAYS AS (quantity * unit_price) STORED`), ona görə miqdar və ya qiymətlə heç vaxt ziddiyyət təşkil etmir.
- Pul üçün `NUMERIC(10, 2)` istifadə olunur, `FLOAT` yox, çünki `FLOAT` yuvarlaqlaşdırma xətası verə bilər.
- `source_date`: sətrin hansı fayldan gəldiyini göstərir (köhnə fayl `2026-10-31`, yeni fayl `2026-11-01`). İnkremental yükləmədə lazımdır (aşağıda Bonuslar bölməsinə baxın).

---

## Məlumat problemləri və qərarlar

### customers.csv (326 sətir → 320 müştəri)

| # | Problem | Say | Nə etdim və niyə |
|---|---|---|---|
| C1 | Eyni `customer_id` iki dəfə yazılıb (eyni adam, bir sətirdə ad BÖYÜK hərflə: `Elnur Həsənli` / `ELNUR HƏSƏNLI`) | 6 ID | Adlar `.str.title()` ilə eyni formaya gətirildi, sonra `customer_id` üzrə təkrarlar silindi. |
| C2 | Şəhər adları 15 cür yazılıb, əslində 5 şəhərdir (`Bakı`, `Baki`, `BAKU`, `baku`; `Gəncə`, `Gence`, `GANJA` ...) | hamısı | Hər yazılışdan "açar" düzəldilir (boşluq silinir, kiçik hərf, `ə→e`, `ı→i`, `ş→sh`) və 5 rəsmi ada bağlanır. Açarla tutulmayan ingiliscə adlar (`Baku`, `Ganja`, `Sumgait`) kiçik `ALIASES` lüğətindədir. Tanınmayan şəhər NaN olur və ekrana xəbərdarlıq çıxır, yəni səhv səssizcə keçmir. |
| C3 | Şəhər adlarının əvvəlində/sonunda görünməyən boşluq (`" Bakı"`, `"baku "`) | 75 | `.strip()` ilə silindi. |
| C4 | Qeydiyyat tarixi 3 formatda: `2024-07-04`, `19.06.2025`, `14/03/2025` | 180 / 77 / 69 | 3 format açıq yazıldı və bir-bir sınandı. `/` olan tarixlərdə birinci rəqəm 12-dən böyük ola bilir, ikinci isə heç vaxt, deməli format gün/ay/il-dir. Avtomatik `format="mixed", dayfirst=True` 67 tarixdə gün ilə ayı **səssizcə** dəyişirdi (`2024-07-04` → 7 aprel), ona görə istifadə olunmadı. |
| C5 | E-poçt boşdur | 20 müştəri | **Saxlanıldı**, mail `NULL` qalır. Bu müştərilərin 161 sifarişi var, mail isə heç bir analitik sualda istifadə olunmur. |

Qeyd: eyni ad, amma fərqli ID olan müştərilər çoxdur (məsələn, iki `Aysel Kərimov`). Onlar fərqli adamlardır, ona görə təkrar **ID ilə** yoxlanılır, adla yox.

### products.csv (60 kitab)

| # | Problem | Say | Nə etdim və niyə |
|---|---|---|---|
| P1 | Kateqoriya 11 cür yazılıb (`Tarix` / `TARIX`, `Uşaq kitabları` / `usaq kitablari`, `bədii ədəbiyyat` / `BƏDİİ` ...) | hamısı | Şəhərlərdəki üsulla 5 kateqoriyaya gətirildi. Açarla tutulmayan `usaq kitablari` (ş əvəzinə s) və `BƏDİİ` (qısaldılmış ad) `ALIASES`-dədir. |
| P2 | Kateqoriyanın sonunda boşluq (`"biznes "`) | 4 | `.strip()` ilə silindi. |
| P3 | `IT` və `Texnologiya` | 5 kitab | **Fərziyyə:** `Texnologiya` ilə birləşdirildi. Kitab adlarından (`Kitab 15`, `Kitab 23` ...) yoxlamaq mümkün olmadı, adlar kateqoriya haqqında məlumat vermir. IT texnologiyanın bir hissəsidir və ayrıca kateqoriya olduğuna dair işarə yoxdur. Real işdə bunu biznesdən soruşardım. |
| P4 | Qiymət qarışıq formatda: `25,00`, `22 AZN`, `12.5 AZN`, `6.00` | 30 | `AZN` silindi, vergül nöqtəyə çevrildi, sonra rəqəmə çevrildi. |
| P5 | Qiymət boşdur (`P001`, `P045`) | 2 | Sifarişlərdəki satış qiyməti ilə dolduruldu: P001 = 12.50, P045 = 18.00. Əsas: qalan 58 kitabda sifarişdəki `unit_price` həmişə kataloq qiymətinə bərabərdir və bu iki kitab da hər sifarişdə eyni qiymətə satılıb. |

Unicode tələsi: Python-da `"İ".lower()` sadə `i` vermir, `i` + görünməyən nöqtə (`U+0307`) verir. Ona görə `BƏDİİ` açarı gözə `bedii` kimi görünsə də lüğətdə tapılmırdı. Həll: `make_key` əvvəlcə `İ`-ni `i` ilə əvəz edir, sonra kiçik hərfə çevirir.

### orders_2026_08_10.csv (2425 sətir → 2357 sifariş yükləndi)

| # | Problem | Say | Nə etdim və niyə |
|---|---|---|---|
| O1 | Tam eyni sətir iki dəfə yazılıb | 25 | `drop_duplicates()` ilə silindi (2425 → 2400). Təkrar sətirlərin bütün sütunları eynidir. |
| O2 | Sifariş vaxtı 3 formatda: `2026-10-28T03:29:40`, `2026-09-06 17:19:32`, `05.10.2026 22:15` | 865 / 799 / 761 | 3 format açıq yazıldı, customers-dəki kimi bir-bir sınandı. Bütün tarixlər avqust–oktyabr 2026 aralığındadır. |
| O3 | Status böyük/kiçik hərflə: `completed`, `Completed`, `COMPLETED` | 491 | Kiçik hərfə çevrildi. 3 status qaldı: `completed`, `cancelled`, `refunded`. |
| O4 | Miqdar mənfidir (`-1`, `-2` ...) | 18 | **Yüklənmir**, səbəbi ilə `data/rejected/rejected_orders.csv`-yə yazılır. Bunlar geri qaytarma deyil: çoxu `completed` statusundadır, qaytarma üçün isə ayrıca `refunded` statusu var. İşarənin səhv olduğunu sübut edə bilmirəm, ona görə təxmin etmirəm. |
| O5 | `customer_id` boşdur | 44 | Bərpa etməyə çalışdım: bu sifarişlər başqa heç bir sətirdə və ya noyabr faylında müştəri ilə görünmür, orders faylında ad və ya mail yoxdur. **Saxlanıldı**, `customer_id = NULL`. Satış realdır, ona görə ümumi gəlirə, aylıq gəlirə və top kitablara daxildir, şəhər və müştəri suallarında isə yoxdur. |
| O6 | Naməlum məhsul `P999` (kataloqda yoxdur) | 26 | Tapmağa çalışdım: P999 həmişə 10.00 AZN-ə satılıb, kataloqda isə 10.00 AZN-lik kitab yoxdur. Kataloq tamdır (P001–P060, hamısı satılıb), yəni bu, itmiş ID-nin səhv yazılışı deyil. **Yüklənmir**, `rejected_orders.csv`-yə yazılır. |
| O7 | Əlavə qayda: `customer_id` var, amma customers-də yoxdur | 0 | Hazırda belə sətir yoxdur. Gələcəkdə olarsa, "naməlum müştəri" səbəbi ilə ayrılacaq. |

Cəmi 43 sətir ayrıldı: 26 naməlum məhsul + 17 mənfi miqdar. 1 sifariş həm mənfi miqdarlı, həm də P999-dur və "naməlum məhsul" kimi qeyd olunub.

**Yüklənməyənlərin gəlirə təsiri:** ayrılan 43 sifarişin 18-i `completed` statuslu P999 sifarişidir (240 AZN). Bu məbləğ ümumi gəlirə daxil deyil, çünki məhsul kataloqda yoxdur.

### orders_2026_11_01.csv (68 sətir, bonus)

| Nə var | Say | Nə oldu |
|---|---|---|
| Yeni sifarişlər (1 noyabr, `O002401`–`O002460`) | 60 | Əlavə olundu |
| Köhnə sifarişlər, statusu dəyişib (hamısı `completed` → `refunded`) | 8 | Mövcud sətirlər yeniləndi, yeni sətir yaranmadı |
| Eyni təmizləmə problemləri: fərqli tarix formatı, status hərfləri | | Köhnə fayldakı qaydalarla təmizləndi |
| `customer_id` boşdur | 1 | O5-dəki kimi saxlanıldı |
| Ayrılan sətir | 0 | Mənfi miqdar və ya naməlum məhsul yoxdur |

### Gəlir və sifariş sayı qaydası

| Status | Sayı | Gəlirə daxildir? | Sifariş sayına daxildir? |
|---|---|---|---|
| `completed` | 1968 | Bəli | Bəli |
| `refunded` | 195 | Xeyr: pul geri qaytarılıb, son nəticə 0-dır | **Bəli**: müştəri sifariş verib və ödəyib, sonra mağazanın verdiyi imkanla qaytarıb |
| `cancelled` | 254 | Xeyr: pul heç alınmayıb | Xeyr |

- Refunded sifarişlərdə pulun **tam** qaytarıldığı fərz edilir, çünki məlumatda qaytarılan məbləğ sütunu yoxdur.
- 3-cü sualdakı müştəri sayı və 4-cü sualdakı faiz yalnız ən azı 1 sayılan (`completed` və ya `refunded`) sifarişi olan müştərilərə görə hesablanır: 319 nəfər. 1 müştərinin (C0236) yalnız ləğv edilmiş sifarişi var.

---

## Bonuslar

### 1. İnkremental yükləmə (`bonus/orders_2026_11_01_cleaning.py`)

Noyabr faylı köhnə məlumatın üstünə yüklənir: 60 yeni sifariş əlavə olunur, statusu dəyişən 8 sifariş isə yenilənir. Bunu upsert edir: `order_id` bazada varsa, sətir yenilənir, yoxdursa əlavə olunur.

**Problem və həll:** upsert "son gələn qalib gəlir" prinsipi ilə işləyir. Noyabr faylından sonra köhnə fayl yenidən işə salınsaydı, 8 sifariş yenə `completed` olardı, yəni köhnə məlumat yenisinin üstünə yazılardı. Bunun qarşısını almaq üçün hər sətrə `source_date` yazılır və yeniləmə yalnız gələn məlumat bazadakından köhnə olmayanda baş verir:

```sql
ON CONFLICT (order_id) DO UPDATE SET ...
WHERE fact_orders.source_date <= EXCLUDED.source_date;
```

Yoxlanıldı: noyabr faylından sonra köhnə fayl iki dəfə yenidən işə salındı, 8 sifariş `refunded` olaraq qaldı, cəmi 2417 sifariş (ikiləşmə yoxdur).

### 2. Keyfiyyət yoxlamaları (`bonus/quality_checks.py`)

Yükləmədən sonra bazanı yoxlayır. Hər yoxlama problemli sətirlərin sayını qaytarır:

| Səviyyə | Yoxlamalar | Nəticə |
|---|---|---|
| `ERROR` (0 olmalıdır) | boş sifariş cədvəli, təkrar `order_id`, mənfi və ya sıfır miqdar, naməlum məhsul, naməlum müştəri, naməlum status, sifarişdə boş vacib sahə, boş şəhər, boş kateqoriya, boş və ya mənfi qiymət | hamısı 0 |
| `WARNING` (bilinən hal, sayı göstərilir) | müştərisi boş sifariş, satış qiymətinin kataloqdan fərqli olması, sifarişin qeydiyyatdan əvvəl olması | 45 / 0 / 0 |

`ERROR` səviyyəli yoxlama uğursuz olsa, skript xəta kodu (`exit 1`) ilə bitir. Docker-də bu, pipeline-ın uğursuz olduğunu göstərir. Test bazasında qəsdən boş şəhər və boş qiymət yaradıldı: skript ikisini də tapdı və `exit 1` ilə bitdi.

Bazadakı `CHECK` və `REFERENCES` səhv məlumatın **girməsinin qarşısını alır**, bu yoxlamalar isə vəziyyəti **ölçür və hesabat verir**. Bəzi problemləri isə constraint ümumiyyətlə tuta bilmir: boş şəhər, qiymət fərqi.

### 3. Docker (`Dockerfile`, `docker-compose.yml`)

- `db`: PostgreSQL 16, `healthcheck` ilə (`pg_isready`).
- `pipeline`: `python:3.13-slim` əsasında, `requirements.txt` quraşdırılır. `depends_on: condition: service_healthy` sayəsində baza tam hazır olanda başlayır.
- `scripts`, `bonus` və `data` qovluqları konteynerə qoşulur (volume). Kod dəyişəndə imici yenidən qurmaq lazım olmur, rejected faylları da kompüterdə görünür.
- Skriptlər `&&` ilə zəncirlənib: biri xəta versə, növbətilər işləmir.

---

## SQL nəticələri

Nəticələr hər iki orders faylı yükləndikdən sonrakı vəziyyətə görədir, yəni `docker compose up`-dan sonra alınan nəticədir.

### 1. Hər ay üzrə ümumi gəlir və sifariş sayı (`sql/q1_monthly_revenue.sql`)

| month | revenue | order_count |
|---|---:|---:|
| 2026-08 | 15 369.60 | 711 |
| 2026-09 | 14 630.30 | 669 |
| 2026-10 | 15 102.60 | 728 |
| 2026-11 | 941.10 | 55 |

Cəmi: 46 043.60 AZN (bütün `completed` sifarişlər) və 2163 sifariş (1968 completed + 195 refunded). Noyabr yalnız 1 günlük məlumatdır. Noyabr faylı 8 köhnə sifarişi `refunded` edəndə avqust–oktyabr gəliri azaldı, sifariş sayı isə dəyişmədi, çünki refunded sifarişlər sayılır.

### 2. Gəlirə görə ən çox satan 5 kitab (`sql/q2_top5_books.sql`)

| product_id | title | category | books_sold | revenue |
|---|---|---|---:|---:|
| P038 | Kitab 38 | Tarix | 61 | 2135.00 |
| P022 | Kitab 22 | Texnologiya | 48 | 1680.00 |
| P007 | Kitab 7 | Biznes | 44 | 1540.00 |
| P006 | Kitab 6 | Biznes | 49 | 1465.10 |
| P053 | Kitab 53 | Tarix | 48 | 1435.20 |

P022 və P053 eyni sayda (48) satılıb, amma P022 bahadır (35.00 vs 29.90), ona görə gəlirdə xeyli öndədir. Sual "gəlirə görə" soruşur, satış sayına görə yox.

### 3. Hər şəhər üzrə gəlir və müştəri sayı (`sql/q3_city_revenue.sql`)

| city | revenue | customer_count |
|---|---:|---:|
| Bakı | 25 535.70 | 181 |
| Gəncə | 7 470.90 | 55 |
| Sumqayıt | 7 072.50 | 51 |
| Şəki | 3 387.20 | 21 |
| Lənkəran | 1 705.10 | 11 |

Şəhərlərin cəmi 45 171.40 AZN-dir. Üstünə müştərisi boş 45 sifarişin 872.20 AZN-i gəlinsə, 1-ci sualdakı 46 043.60 AZN alınır. Bakıda 182 müştəri qeydiyyatdadır, amma birinin yalnız ləğv edilmiş sifarişi var, ona görə 181 sayılır.

### 4. Müştərilərin neçə faizi 1-dən çox sifariş verib? (`sql/q4_repeat_customers.sql`)

| customers_with_orders | repeat_customers | repeat_percent |
|---:|---:|---:|
| 319 | 315 | 98.75 |

Sifariş verən 319 müştərinin 315-i (98.75%) 1-dən çox sifariş verib. Rəqəm yüksəkdir, amma məntiqlidir: bir müştəri orta hesabla 6.7 sifariş verib (ən çox 15), yalnız 4 müştərinin 1 sifarişi var.

### 5. Hər kateqoriyada gəlirə görə 1-ci yerdə olan kitab (`sql/q5_top_book_per_category.sql`)

| category | product_id | title | revenue |
|---|---|---|---:|
| Tarix | P038 | Kitab 38 | 2135.00 |
| Texnologiya | P022 | Kitab 22 | 1680.00 |
| Biznes | P007 | Kitab 7 | 1540.00 |
| Bədii ədəbiyyat | P029 | Kitab 29 | 1210.00 |
| Uşaq kitabları | P003 | Kitab 3 | 1188.00 |

`RANK() OVER (PARTITION BY category ORDER BY revenue DESC)` istifadə olunub. `ROW_NUMBER()` yox, çünki iki kitabın gəliri bərabər olsa, `RANK()` hər ikisini 1-ci yerdə göstərir, `ROW_NUMBER()` isə birini təsadüfi seçərdi. Hazırda bərabərlik yoxdur.

---

## Daha çox imkan olsaydı

Bu işlər məlumatda olmayan məlumatı və ya biznesin cavabını tələb edir, ona görə hazırda edilə bilmədi:

- **Biznesdən soruşardım:** IT ayrıca kateqoriyadırmı; P999 hansı məhsuldur; mənfi miqdarlar nə deməkdir (daxiletmə səhvi, yoxsa başqa bir şey); boş `customer_id`-li sifarişlər kimə aiddir.
- **Qismən qaytarmalar:** məlumatda qaytarılan məbləğ sütunu olsaydı, refund-u tam yox, real məbləğlə gəlirdən çıxarardım.
- **Şəhər adları üçün standart siyahı:** məlumat daha böyük olsaydı (məsələn, 1 milyon sətir və yüzlərlə şəhər), adları əl ilə yazılmış lüğət əvəzinə GeoNames kimi standart siyahı ilə uyğunlaşdırar, tanınmayan adları isə yoxlanılmaq üçün ayrıca hesabata çıxarardım.

---

Tapşırığa sərf olunan vaxt: praktiki hissələr təxminən 4 saat çəkdi; bundan əlavə kodu nəzərdən keçirməyə vaxt ayıracam.

AI alətləri: Claude-dan məlumat problemlərini tapmaq, hər addımı izah etmək, kod yazmaq və nəticələri yoxlamaq üçün istifadə etdim. Təmizləmə və gəlir qərarlarını (IT, boş müştəri, P999, statuslar) özüm verdim və kodun hər sətrini oxuyub anladım.