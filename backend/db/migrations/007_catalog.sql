-- 007_catalog
-- Consumer catalog: one visible record per (Uzbek name, preparation state).
-- Other records with the same display name (cultivars, repeated USDA samples, restaurant variants)
-- point to the visible one via variant_of_id and stay in the database (provenance kept).
-- Records with no Uzbek/Russian name are hidden from the catalog until translated.
ALTER TABLE food_items ADD COLUMN IF NOT EXISTS variant_of_id uuid REFERENCES food_items(id) ON DELETE SET NULL;
ALTER TABLE food_items ADD COLUMN IF NOT EXISTS catalog_visible boolean NOT NULL DEFAULT true;
CREATE INDEX IF NOT EXISTS ix_food_items_variant_of ON food_items(variant_of_id) WHERE variant_of_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_food_items_catalog ON food_items(catalog_visible) WHERE catalog_visible;
INSERT INTO schema_migrations(version) VALUES ('007_catalog') ON CONFLICT DO NOTHING;
