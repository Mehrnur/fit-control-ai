# Fit Control AI — Food Database, Nutrition Engine, API va Flutter ilova

Fit Control AI'ning barcha kaloriya va oziqaviy hisob-kitoblari uchun yagona, manbasi kuzatiladigan
oziq-ovqat bazasi.

```
backend/   Python + FastAPI + PostgreSQL (Supabase) — schema, importerlar, qidiruv, retseptlar, AI
mobile/    Flutter + Dart + Drift (offline SQLite) — qidiruv, tafsilot, porsiya, kundalik, retsept, AI kamera
```

## Asosiy qoidalar

* Barcha nutrient qiymatlari **100 g uchun** saqlanadi (`is_liquid=true` bo‘lsa 100 ml).
* Noma’lum qiymat — `NULL`. Hech qachon 0 deb yozilmaydi; retsept hisobida ham noma’lum qoladi.
* Har bir yozuvda `source_id` + `source_record_id` (masalan USDA `fdc_id`), har bir nutrient qiymatida esa
  o‘z manbasi va manbadagi nutrient ID (`food_nutrients.source_nutrient_id`) bor.
* Ishonchlilik: **A** analitik (USDA Foundation), **B** rasmiy baza (SR Legacy, FNDDS, CoFID),
  **C** yorliq / hisoblangan retsept / taxminiy o‘lchov, **D** AI taxmini yoki foydalanuvchi ma’lumoti.
* Porsiya hech qachon avtomatik 100 g emas: mahsulotda o‘lchov bo‘lmasa, xato qaytadi.
* AI natijasi foydalanuvchi tasdiqlamaguncha kundalikka yozilmaydi.

## Manbalar va litsenziyalar

| Manba | Litsenziya | Ishlatilishi |
|---|---|---|
| USDA FoodData Central (Foundation, SR Legacy, FNDDS, Branded) | Public domain / CC0 1.0 — FDC'ni manba sifatida ko‘rsatish so‘raladi | Asosiy manba |
| UK CoFID 2021 (McCance & Widdowson) | Open Government Licence v3.0 — atributsiya majburiy | Qo‘shimcha manba |
| FAO/INFOODS | CC BY 4.0 (har bir jadvalning o‘z sharti bo‘lishi mumkin); FAO homiyligini ko‘rsatish taqiqlangan | Standartlashtirish va taqqoslash |

To‘liq atributsiya matnlari: `backend/data/sources.json` va `GET /api/food-sources`.

## Backend: ishga tushirish

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env          # DATABASE_URL, SUPABASE_URL, OPENAI_API_KEY ...
python -m fitfood.cli migrate # jadvallar + manbalar + 20 kategoriya + nutrient ta'riflari
uvicorn fitfood.api.main:app --reload
```

### Haqiqiy ma’lumotni import qilish

1. https://fdc.nal.usda.gov/download-datasets sahifasidan **CSV** yuklamalarini oling
   (SR Legacy, Foundation, FNDDS; Branded juda katta, ~3 GB). Kalit kerak emas.
2. Arxivni oching va import qiling (qayta ishga tushirish dublikat yaratmaydi):
   ```bash
   python -m fitfood.importers.usda_importer csv --dir ~/data/FoodData_Central_sr_legacy_food_csv_2018-04 --dataset sr_legacy
   python -m fitfood.importers.usda_importer csv --dir ~/data/FoodData_Central_foundation_food_csv_<sana> --dataset foundation
   python -m fitfood.importers.usda_importer csv --dir ~/data/FoodData_Central_survey_food_csv_<sana> --dataset fndds
   ```
3. CoFID: gov.uk sahifasidan 2021 xlsx faylini oling:
   `python -m fitfood.importers.cofID_importer --xlsx McCance_Widdowsons_..._2021.xlsx`
4. O‘zbek retseptlari va dublikatlar:
   ```bash
   python -m fitfood.cli recipes
   python -m fitfood.cli duplicates
   python -m fitfood.cli stats
   ```
5. Import xato bo‘lsa — butun batch avtomatik bekor bo‘ladi. Commit bo‘lgan batch'ni qaytarish:
   `python -m fitfood.importers.usda_importer rollback <batch_id>` (`food_import_logs` jadvalida).

USDA API (yangi branded mahsulot, shtrix-kod qidirish) uchun `USDA_API_KEY` kerak:
`python -m fitfood.importers.usda_importer api --query "yogurt" --data-type Branded`.

### Supabase

`DATABASE_URL` sifatida Supabase Postgres ulanishini bering va `migrate` ni ishga tushiring.
`003_supabase.sql` Supabase'da avtomatik: `auth.users` ga FK, barcha jadvallarda RLS (ma’lumotnoma
o‘qish ochiq, foydalanuvchi ma’lumoti faqat egasiga), `food-images` private bucket.
Backend Supabase access token'ni JWKS orqali tekshiradi (ES256/RS256); eski HS256 loyihalarda
`/auth/v1/user` orqali.

### API

| Method | Yo‘l | Vazifasi |
|---|---|---|
| GET | `/api/foods` | ro‘yxat (kategoriya, holat, manba filtri) |
| GET | `/api/foods/search?q=&category=&brand=&state=raw\|cooked` | UZ/RU/EN, sinonim, translit, xatoga chidamli qidiruv |
| GET | `/api/foods/{id}` | tafsilot, porsiyalar, boshqa tayyorlanish holatlari |
| GET | `/api/foods/{id}/nutrients?quantity=&unit=` | barcha nutrientlar + yeyilgan miqdor hisobi |
| GET | `/api/foods/barcode/{code}` | shtrix-kod bo‘yicha |
| GET | `/api/foods/offline-pack` | mobil ilova uchun SQLite paket |
| GET | `/api/foods/recent` | oldingi ovqatlar |
| GET | `/api/food-categories`, `/api/food-sources` | ma’lumotnomalar |
| GET | `/api/recipes`, `/api/recipes/{id}` | retseptlar va ingredient hisobi |
| POST | `/api/recipes/calculate`, `/api/recipes` | retsept hisoblash / saqlash |
| POST | `/api/foods/custom`, `/api/foods/verify` | o‘z mahsuloti (D), tekshiruvga yuborish |
| POST | `/api/foods/ai-recognition` (+ `/{id}/confirm`, `/{id}/reject`) | rasm orqali aniqlash |
| POST/GET | `/api/diary`, `/api/favorites` | kundalik (offline sync, idempotent), sevimlilar |

Swagger: `http://localhost:8000/docs`.

### Retsept formulasi

```
Jami X          = Σ (ingredientning 100 g dagi X × ingredient grammi / 100 × retention_factor)
100 g dagi X    = Jami X / tayyor taom vazni × 100
Porsiyadagi X   = 100 g dagi X × porsiya grammi / 100
```
Ingredient vazni — ingredient yozuvining holatida (odatda xom). Tayyor taom vazni alohida kiritiladi
(tarozida tortilgani eng aniq; `yield_factor` bilan berilsa natija **taxminiy** belgilanadi).
`retention_factor` — taomda qolgan ulush (masalan qovurishdan qolgan yog‘ 0.6).

## Serverga joylash (backend)

`backend/Dockerfile` tayyor, `/health` tekshiruvi bor. Baza — Supabase Postgres.

```bash
cd backend
docker compose up --build            # lokal: Postgres 16 + API (http://localhost:8000/docs)
```

Hosting uchun (Render, Fly.io, Railway, Cloud Run — Dockerfile hammasida ishlaydi):
`backend/render.yaml` — Render Blueprint. Kalitlar (DATABASE_URL, SUPABASE_URL, OPENAI_API_KEY)
platformaning sozlamalariga kiritiladi, kodga yoki rasmga emas.

## Mobile (Flutter)

```bash
cd mobile
flutter pub get
dart run build_runner build
flutter run --dart-define=SUPABASE_URL=https://<ref>.supabase.co \
            --dart-define=SUPABASE_ANON_KEY=<publishable key> \
            --dart-define=API_BASE_URL=https://<backend>
```

## Testlar

```bash
cd backend && pytest -q      # lokal PostgreSQL kerak (TEST_ADMIN_DATABASE_URL)
cd mobile && flutter test
```

## Muhim eslatmalar

* `backend/data/uzbek_recipes.json` dagi 26 taom / 37 variant — **qoralama nisbatlar**: nutrientlar rasmiy
  ingredient ma’lumotidan hisoblanadi, lekin ingredient grammlari va tayyor vazn mahalliy tortish bilan
  tasdiqlanishi kerak. Shuning uchun ular C sifat va "taxminiy" belgisi bilan saqlanadi.
* `piyola` (250 ml) va `kosa` (500 ml) grammlari USDA cup vaznidan hisoblanadi, taxminiy (C).
  Hajmni `.env` da o‘zgartirish mumkin.
* UZ/RU nomlar `backend/data/lexicon.json` lug‘atidan avtomatik tuziladi (`name_translation='auto'`),
  lug‘atda yo‘q mahsulotlar hozircha faqat inglizcha (`missing`).
