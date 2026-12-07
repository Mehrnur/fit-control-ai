-- Fit Control AI — Food database schema (PostgreSQL 14+)
-- Barcha oziqaviy qiymatlar 100 g (yoki ichimliklar uchun 100 ml) uchun saqlanadi.
-- Noma'lum qiymat = NULL. Hech qachon 0 bilan almashtirilmaydi.

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS pg_trgm;    -- typo-tolerant search
CREATE EXTENSION IF NOT EXISTS unaccent;

-- ---------------------------------------------------------------- enums
CREATE TYPE preparation_state AS ENUM (
  'raw', 'boiled', 'steamed', 'baked', 'roasted', 'fried', 'deep_fried',
  'grilled', 'broiled', 'stewed', 'braised', 'poached', 'scrambled',
  'microwaved', 'dried', 'canned', 'frozen', 'smoked', 'cooked', 'prepared',
  'not_applicable', 'unknown'
);
CREATE TYPE data_quality AS ENUM ('A', 'B', 'C', 'D');
CREATE TYPE portion_unit AS ENUM (
  'g', 'ml', 'piece', 'slice', 'piyola', 'kosa', 'cup', 'tbsp', 'tsp', 'serving'
);
CREATE TYPE alias_lang AS ENUM ('uz', 'uz_cyrl', 'ru', 'en', 'translit');
CREATE TYPE translation_status AS ENUM ('verified', 'auto', 'missing');
CREATE TYPE import_status AS ENUM ('running', 'completed', 'failed', 'rolled_back');
CREATE TYPE verification_status AS ENUM ('pending', 'approved', 'rejected', 'needs_changes');
CREATE TYPE ai_analysis_status AS ENUM ('pending_confirmation', 'confirmed', 'rejected', 'expired');

-- ---------------------------------------------------------------- sources
CREATE TABLE food_sources (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code            text NOT NULL UNIQUE,          -- USDA_SR_LEGACY, UK_COFID_2021, FIT_RECIPE, USER, AI ...
  name            text NOT NULL,
  publisher       text,
  url             text,
  version         text,
  license         text NOT NULL,                 -- 'CC0-1.0', 'OGL-UK-3.0', 'CC-BY-4.0', 'internal'
  attribution     text,
  default_quality data_quality NOT NULL,
  is_official     boolean NOT NULL DEFAULT false,
  notes           text,
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------- categories
CREATE TABLE food_categories (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code        text NOT NULL UNIQUE,              -- fruits, vegetables, uzbek_foods ...
  name_uz     text NOT NULL,
  name_ru     text NOT NULL,
  name_en     text NOT NULL,
  parent_id   uuid REFERENCES food_categories(id) ON DELETE SET NULL,
  sort_order  int NOT NULL DEFAULT 0,
  icon        text,
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------- brands
CREATE TABLE food_brands (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name        text NOT NULL,
  name_norm   text NOT NULL UNIQUE,
  owner       text,
  country     text,
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------- import logs (before items: items reference batch)
CREATE TABLE food_import_logs (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id       uuid NOT NULL REFERENCES food_sources(id),
  importer        text NOT NULL,                 -- usda_importer, cofid_importer
  dataset_file    text,
  dataset_sha256  text,
  status          import_status NOT NULL DEFAULT 'running',
  started_at      timestamptz NOT NULL DEFAULT now(),
  finished_at     timestamptz,
  rows_read       int NOT NULL DEFAULT 0,
  rows_inserted   int NOT NULL DEFAULT 0,
  rows_updated    int NOT NULL DEFAULT 0,
  rows_skipped    int NOT NULL DEFAULT 0,
  rows_rejected   int NOT NULL DEFAULT 0,
  issues          jsonb NOT NULL DEFAULT '[]'::jsonb,
  error           text
);

-- ---------------------------------------------------------------- food items
CREATE TABLE food_items (
  id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name_uz            text,
  name_ru            text,
  name_en            text NOT NULL,
  name_translation   translation_status NOT NULL DEFAULT 'missing',
  category_id        uuid NOT NULL REFERENCES food_categories(id),
  description_uz     text,
  description_ru     text,
  description_en     text,
  scientific_name    text,
  brand_id           uuid REFERENCES food_brands(id) ON DELETE SET NULL,
  brand_name         text,
  barcode            text,                       -- primary GTIN; all GTINs live in food_barcodes
  preparation_state  preparation_state NOT NULL DEFAULT 'unknown',
  base_food_key      text,                       -- groups raw/boiled/fried variants of one food: 'potato'
  edible_portion     numeric(5,4) CHECK (edible_portion IS NULL OR (edible_portion > 0 AND edible_portion <= 1)),
  is_liquid          boolean NOT NULL DEFAULT false,  -- true => values are per 100 ml

  -- per 100 g. NULL = unknown.
  calories_kcal      numeric(7,2) CHECK (calories_kcal   IS NULL OR calories_kcal   BETWEEN 0 AND 950),
  protein_g          numeric(6,3) CHECK (protein_g       IS NULL OR protein_g       BETWEEN 0 AND 100),
  fat_g              numeric(6,3) CHECK (fat_g           IS NULL OR fat_g           BETWEEN 0 AND 100),
  carbohydrate_g     numeric(6,3) CHECK (carbohydrate_g  IS NULL OR carbohydrate_g  BETWEEN 0 AND 100),
  fiber_g            numeric(6,3) CHECK (fiber_g         IS NULL OR fiber_g         BETWEEN 0 AND 100),
  sugar_g            numeric(6,3) CHECK (sugar_g         IS NULL OR sugar_g         BETWEEN 0 AND 100),
  saturated_fat_g    numeric(6,3) CHECK (saturated_fat_g IS NULL OR saturated_fat_g BETWEEN 0 AND 100),
  trans_fat_g        numeric(6,3) CHECK (trans_fat_g     IS NULL OR trans_fat_g     BETWEEN 0 AND 100),
  sodium_mg          numeric(9,3) CHECK (sodium_mg       IS NULL OR sodium_mg       BETWEEN 0 AND 40000),
  potassium_mg       numeric(9,3) CHECK (potassium_mg    IS NULL OR potassium_mg    >= 0),
  calcium_mg         numeric(9,3) CHECK (calcium_mg      IS NULL OR calcium_mg      >= 0),
  iron_mg            numeric(8,3) CHECK (iron_mg         IS NULL OR iron_mg         >= 0),
  magnesium_mg       numeric(8,3) CHECK (magnesium_mg    IS NULL OR magnesium_mg    >= 0),
  cholesterol_mg     numeric(8,3) CHECK (cholesterol_mg  IS NULL OR cholesterol_mg  >= 0),
  water_g            numeric(6,3) CHECK (water_g         IS NULL OR water_g         BETWEEN 0 AND 100),

  source_id          uuid NOT NULL REFERENCES food_sources(id),
  source_record_id   text NOT NULL,              -- USDA fdc_id, CoFID food code, recipe id ...
  source_description text,                       -- original name exactly as in source
  data_quality       data_quality NOT NULL,
  confidence         numeric(3,2) NOT NULL DEFAULT 1.00 CHECK (confidence BETWEEN 0 AND 1),
  is_active          boolean NOT NULL DEFAULT true,
  duplicate_of_id    uuid REFERENCES food_items(id) ON DELETE SET NULL,
  popularity         int NOT NULL DEFAULT 0,     -- usage counter, drives offline pack & ranking
  import_batch_id    uuid REFERENCES food_import_logs(id) ON DELETE SET NULL,
  content_hash       text,                       -- hash of source payload: skip unchanged rows on re-import
  created_at         timestamptz NOT NULL DEFAULT now(),
  updated_at         timestamptz NOT NULL DEFAULT now(),

  CONSTRAINT uq_food_source_record UNIQUE (source_id, source_record_id),
  -- macro sanity: protein+fat+carb+water can't exceed 100 g (+ small tolerance for rounding)
  CONSTRAINT ck_macro_sum CHECK (
    coalesce(protein_g,0) + coalesce(fat_g,0) + coalesce(carbohydrate_g,0) + coalesce(water_g,0) <= 105
  ),
  CONSTRAINT ck_sat_le_fat CHECK (saturated_fat_g IS NULL OR fat_g IS NULL OR saturated_fat_g <= fat_g + 0.5),
  CONSTRAINT ck_sugar_le_carb CHECK (sugar_g IS NULL OR carbohydrate_g IS NULL OR sugar_g <= carbohydrate_g + 0.5)
);
CREATE INDEX ix_food_items_category ON food_items(category_id) WHERE is_active;
CREATE INDEX ix_food_items_brand ON food_items(brand_id) WHERE brand_id IS NOT NULL;
CREATE INDEX ix_food_items_prep ON food_items(preparation_state);
CREATE INDEX ix_food_items_base_key ON food_items(base_food_key) WHERE base_food_key IS NOT NULL;
CREATE INDEX ix_food_items_popularity ON food_items(popularity DESC) WHERE is_active;
CREATE INDEX ix_food_items_batch ON food_items(import_batch_id);
CREATE INDEX ix_food_items_barcode ON food_items(barcode) WHERE barcode IS NOT NULL;

-- ---------------------------------------------------------------- nutrients (full vector + per-value provenance)
CREATE TABLE nutrient_definitions (
  id            serial PRIMARY KEY,
  code          text NOT NULL UNIQUE,           -- energy_kcal, protein_g, vitamin_c_mg ...
  name_uz       text, name_ru text, name_en text NOT NULL,
  unit          text NOT NULL,                  -- g, mg, ug, kcal, IU
  usda_nutrient_ids int[] NOT NULL DEFAULT '{}', -- FDC nutrient.id values, priority order
  sort_order    int NOT NULL DEFAULT 0
);

CREATE TABLE food_nutrients (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  food_id         uuid NOT NULL REFERENCES food_items(id) ON DELETE CASCADE,
  nutrient_id     int  NOT NULL REFERENCES nutrient_definitions(id),
  amount_per_100g numeric(12,4) NOT NULL CHECK (amount_per_100g >= 0), -- unknown => no row
  source_id       uuid NOT NULL REFERENCES food_sources(id),
  source_nutrient_id text,                      -- e.g. FDC nutrient id '1008'
  derivation      text,                         -- analytical / calculated / label / imputed
  data_points     int,
  min_value       numeric(12,4),
  max_value       numeric(12,4),
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_food_nutrient UNIQUE (food_id, nutrient_id)
);
CREATE INDEX ix_food_nutrients_nutrient ON food_nutrients(nutrient_id);

-- ---------------------------------------------------------------- portions
CREATE TABLE food_portions (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  food_id         uuid NOT NULL REFERENCES food_items(id) ON DELETE CASCADE,
  unit            portion_unit NOT NULL,
  amount          numeric(8,3) NOT NULL DEFAULT 1 CHECK (amount > 0),  -- "1" cup, "0.5" cup
  label_uz        text, label_ru text, label_en text,                  -- "1 o'rtacha dona (Ø 7.5 sm)"
  size            text,                                                -- small / medium / large
  gram_weight     numeric(9,3) NOT NULL CHECK (gram_weight > 0 AND gram_weight <= 5000),
  source_id       uuid NOT NULL REFERENCES food_sources(id),
  source_record_id text,
  data_quality    data_quality NOT NULL,
  is_estimated    boolean NOT NULL DEFAULT false,
  is_default      boolean NOT NULL DEFAULT false,
  sort_order      int NOT NULL DEFAULT 0,
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_food_portions_food ON food_portions(food_id);
CREATE UNIQUE INDEX uq_food_portion ON food_portions(food_id, unit, amount, coalesce(size,''), coalesce(label_en,''));
CREATE UNIQUE INDEX uq_food_portion_default ON food_portions(food_id) WHERE is_default;

-- ---------------------------------------------------------------- aliases (multilingual search)
CREATE TABLE food_aliases (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  food_id     uuid NOT NULL REFERENCES food_items(id) ON DELETE CASCADE,
  alias       text NOT NULL,
  lang        alias_lang NOT NULL,
  alias_norm  text NOT NULL,                    -- lowercase, Latin-transliterated, punctuation-free
  is_primary  boolean NOT NULL DEFAULT false,   -- the item's display name in that language
  weight      real NOT NULL DEFAULT 1.0,        -- ranking boost: primary 1.0, synonym 0.8, translit 0.6
  created_at  timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_food_alias UNIQUE (food_id, lang, alias_norm)
);
CREATE INDEX ix_food_aliases_trgm ON food_aliases USING gin (alias_norm gin_trgm_ops);
CREATE INDEX ix_food_aliases_prefix ON food_aliases (alias_norm text_pattern_ops);
CREATE INDEX ix_food_aliases_food ON food_aliases(food_id);

-- ---------------------------------------------------------------- barcodes
CREATE TABLE food_barcodes (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  food_id     uuid NOT NULL REFERENCES food_items(id) ON DELETE CASCADE,
  barcode     text NOT NULL CHECK (barcode ~ '^[0-9]{8,14}$'),
  barcode_type text,                            -- EAN13, UPC-A, GTIN14
  source_id   uuid NOT NULL REFERENCES food_sources(id),
  created_at  timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_barcode UNIQUE (barcode)
);
CREATE INDEX ix_food_barcodes_food ON food_barcodes(food_id);

-- ---------------------------------------------------------------- recipes
-- Each recipe produces a food_items row (category uzbek_foods / international_foods,
-- source FIT_RECIPE or USER) whose nutrient columns are the calculated per-100g values.
CREATE TABLE food_recipes (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  food_id          uuid UNIQUE REFERENCES food_items(id) ON DELETE SET NULL,
  code             text UNIQUE,                 -- osh_toshkent, osh_samarqand ...
  dish_key         text NOT NULL,               -- osh, manti, somsa ... groups variants
  name_uz          text NOT NULL, name_ru text, name_en text,
  variant_uz       text, variant_ru text, variant_en text,
  region           text,
  cooking_method_uz text, cooking_method_ru text, cooking_method_en text,
  owner_user_id    uuid,                         -- NULL = system recipe
  is_public        boolean NOT NULL DEFAULT true,
  source_id        uuid NOT NULL REFERENCES food_sources(id),
  source_reference text,                         -- book / url / "family recipe, verified by X"
  data_quality     data_quality NOT NULL DEFAULT 'C',
  is_estimated     boolean NOT NULL DEFAULT true,
  estimation_notes jsonb NOT NULL DEFAULT '[]'::jsonb,
  verified_at      timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_food_recipes_dish ON food_recipes(dish_key);
CREATE INDEX ix_food_recipes_owner ON food_recipes(owner_user_id) WHERE owner_user_id IS NOT NULL;

CREATE TABLE recipe_ingredients (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  recipe_id        uuid NOT NULL REFERENCES food_recipes(id) ON DELETE CASCADE,
  food_id          uuid NOT NULL REFERENCES food_items(id),
  ingredient_name  text NOT NULL,               -- as written in the recipe
  weight_g         numeric(9,2) NOT NULL CHECK (weight_g > 0), -- weight in the state of food_id (normally raw)
  retention_factor numeric(4,3) NOT NULL DEFAULT 1.0 CHECK (retention_factor > 0 AND retention_factor <= 1),
                                               -- share that stays in the dish (frying oil ~ <1)
  is_optional      boolean NOT NULL DEFAULT false,
  sort_order       int NOT NULL DEFAULT 0,
  notes            text,
  CONSTRAINT uq_recipe_ingredient UNIQUE (recipe_id, sort_order)
);
CREATE INDEX ix_recipe_ingredients_recipe ON recipe_ingredients(recipe_id);
CREATE INDEX ix_recipe_ingredients_food ON recipe_ingredients(food_id);

CREATE TABLE recipe_yields (
  id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  recipe_id           uuid NOT NULL UNIQUE REFERENCES food_recipes(id) ON DELETE CASCADE,
  raw_total_weight_g  numeric(10,2) NOT NULL CHECK (raw_total_weight_g > 0),
  final_weight_g      numeric(10,2) NOT NULL CHECK (final_weight_g > 0),
  final_weight_measured boolean NOT NULL DEFAULT false, -- false => estimated, result is approximate
  servings            numeric(6,2) CHECK (servings IS NULL OR servings > 0),
  serving_weight_g    numeric(8,2) CHECK (serving_weight_g IS NULL OR serving_weight_g > 0),
  total_calories_kcal numeric(10,2), total_protein_g numeric(9,3), total_fat_g numeric(9,3),
  total_carbohydrate_g numeric(9,3), total_fiber_g numeric(9,3),
  per100_calories_kcal numeric(7,2), per100_protein_g numeric(6,3), per100_fat_g numeric(6,3),
  per100_carbohydrate_g numeric(6,3), per100_fiber_g numeric(6,3),
  calculated_at       timestamptz,
  calculation_warnings jsonb NOT NULL DEFAULT '[]'::jsonb
);

-- ---------------------------------------------------------------- verification
CREATE TABLE food_verification (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  food_id       uuid REFERENCES food_items(id) ON DELETE CASCADE,
  recipe_id     uuid REFERENCES food_recipes(id) ON DELETE CASCADE,
  status        verification_status NOT NULL DEFAULT 'pending',
  requested_by  uuid,
  reviewed_by   uuid,
  check_results jsonb NOT NULL DEFAULT '[]'::jsonb,  -- output of data_validator
  proposed_quality data_quality,
  evidence_url  text,
  comment       text,
  created_at    timestamptz NOT NULL DEFAULT now(),
  reviewed_at   timestamptz,
  CONSTRAINT ck_verification_target CHECK (food_id IS NOT NULL OR recipe_id IS NOT NULL)
);
CREATE INDEX ix_food_verification_status ON food_verification(status);

-- ---------------------------------------------------------------- AI analyses
CREATE TABLE food_ai_analyses (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         uuid NOT NULL,
  image_sha256    text,
  image_url       text,
  model           text NOT NULL,
  raw_response    jsonb NOT NULL,
  detected_items  jsonb NOT NULL,        -- [{label, matched_food_id, grams_min, grams_max, kcal_min, kcal_max, confidence, is_ai_estimate}]
  overall_confidence numeric(3,2),
  status          ai_analysis_status NOT NULL DEFAULT 'pending_confirmation',
  confirmed_at    timestamptz,
  created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_food_ai_analyses_user ON food_ai_analyses(user_id, created_at DESC);

-- ---------------------------------------------------------------- user content
CREATE TABLE user_custom_foods (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       uuid NOT NULL,
  food_id       uuid NOT NULL UNIQUE REFERENCES food_items(id) ON DELETE CASCADE,
  is_private    boolean NOT NULL DEFAULT true,
  submitted_for_verification boolean NOT NULL DEFAULT false,
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_user_custom_foods_user ON user_custom_foods(user_id);

CREATE TABLE user_custom_recipes (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       uuid NOT NULL,
  recipe_id     uuid NOT NULL UNIQUE REFERENCES food_recipes(id) ON DELETE CASCADE,
  is_private    boolean NOT NULL DEFAULT true,
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_user_custom_recipes_user ON user_custom_recipes(user_id);

-- Diary entries only get written after the user confirms (AI or manual).
CREATE TABLE food_diary_entries (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       uuid NOT NULL,
  food_id       uuid NOT NULL REFERENCES food_items(id),
  eaten_at      timestamptz NOT NULL DEFAULT now(),
  meal          text CHECK (meal IN ('breakfast','lunch','dinner','snack')),
  quantity      numeric(8,3) NOT NULL CHECK (quantity > 0),
  unit          portion_unit NOT NULL,
  portion_id    uuid REFERENCES food_portions(id),
  grams         numeric(9,2) NOT NULL CHECK (grams > 0),
  calories_kcal numeric(8,2), protein_g numeric(7,2), fat_g numeric(7,2), carbohydrate_g numeric(7,2),
  ai_analysis_id uuid REFERENCES food_ai_analyses(id),
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_food_diary_user_date ON food_diary_entries(user_id, eaten_at DESC);

CREATE TABLE user_favorite_foods (
  user_id    uuid NOT NULL,
  food_id    uuid NOT NULL REFERENCES food_items(id) ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, food_id)
);

-- ---------------------------------------------------------------- updated_at trigger
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at = now(); RETURN NEW; END $$ LANGUAGE plpgsql;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['food_sources','food_categories','food_brands','food_items',
                           'food_nutrients','food_portions','food_recipes']
  LOOP
    EXECUTE format('CREATE TRIGGER trg_%s_updated BEFORE UPDATE ON %I
                    FOR EACH ROW EXECUTE FUNCTION set_updated_at()', t, t);
  END LOOP;
END $$;

CREATE TABLE schema_migrations (version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now());
INSERT INTO schema_migrations(version) VALUES ('001_init');

COMMIT;
