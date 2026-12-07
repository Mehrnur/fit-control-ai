-- Supabase-only hardening. On plain PostgreSQL (no `auth` schema) this migration is a no-op.
-- The FastAPI backend connects with a privileged role and bypasses RLS; these policies make sure the
-- Supabase Data API (anon / authenticated keys) can never read other users' data or write reference data.
DO $$
DECLARE t text;
BEGIN
  IF to_regclass('auth.users') IS NULL THEN
    RAISE NOTICE '003_supabase: auth schema not found, skipping';
    RETURN;
  END IF;

  -- user-owned tables → auth.users
  ALTER TABLE user_custom_foods   ADD CONSTRAINT fk_ucf_user  FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE CASCADE;
  ALTER TABLE user_custom_recipes ADD CONSTRAINT fk_ucr_user  FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE CASCADE;
  ALTER TABLE food_diary_entries  ADD CONSTRAINT fk_diary_user FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE CASCADE;
  ALTER TABLE food_ai_analyses    ADD CONSTRAINT fk_ai_user   FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE CASCADE;
  ALTER TABLE user_favorite_foods ADD CONSTRAINT fk_fav_user  FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE CASCADE;

  -- RLS everywhere
  FOREACH t IN ARRAY ARRAY['food_sources','food_categories','food_brands','food_items','food_nutrients','food_portions',
      'food_aliases','food_barcodes','food_recipes','recipe_ingredients','recipe_yields','food_import_logs',
      'food_import_changes','food_verification','food_ai_analyses','user_custom_foods','user_custom_recipes',
      'food_diary_entries','user_favorite_foods','nutrient_definitions','schema_migrations']
  LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
  END LOOP;

  -- public read of reference data (no write policies → writes only via backend)
  FOREACH t IN ARRAY ARRAY['food_sources','food_categories','food_brands','nutrient_definitions']
  LOOP
    EXECUTE format('CREATE POLICY %I ON %I FOR SELECT TO anon, authenticated USING (true)', 'read_'||t, t);
  END LOOP;
  CREATE POLICY read_food_items ON food_items FOR SELECT TO anon, authenticated USING (
    is_active AND NOT EXISTS (SELECT 1 FROM user_custom_foods u WHERE u.food_id = food_items.id
                              AND u.is_private AND u.user_id <> auth.uid()));
  FOREACH t IN ARRAY ARRAY['food_nutrients','food_portions','food_aliases','food_barcodes']
  LOOP
    EXECUTE format('CREATE POLICY %I ON %I FOR SELECT TO anon, authenticated USING (
       EXISTS (SELECT 1 FROM food_items f WHERE f.id = %I.food_id))', 'read_'||t, t, t);
  END LOOP;
  CREATE POLICY read_recipes ON food_recipes FOR SELECT TO anon, authenticated USING (is_public OR owner_user_id = auth.uid());
  CREATE POLICY read_recipe_ingredients ON recipe_ingredients FOR SELECT TO anon, authenticated USING (
    EXISTS (SELECT 1 FROM food_recipes r WHERE r.id = recipe_ingredients.recipe_id));
  CREATE POLICY read_recipe_yields ON recipe_yields FOR SELECT TO anon, authenticated USING (
    EXISTS (SELECT 1 FROM food_recipes r WHERE r.id = recipe_yields.recipe_id));

  -- owner-only user data
  CREATE POLICY own_diary ON food_diary_entries FOR ALL TO authenticated USING (user_id = auth.uid()) WITH CHECK (user_id = auth.uid());
  CREATE POLICY own_favorites ON user_favorite_foods FOR ALL TO authenticated USING (user_id = auth.uid()) WITH CHECK (user_id = auth.uid());
  CREATE POLICY own_ai ON food_ai_analyses FOR SELECT TO authenticated USING (user_id = auth.uid());
  CREATE POLICY own_custom_foods ON user_custom_foods FOR SELECT TO authenticated USING (user_id = auth.uid());
  CREATE POLICY own_custom_recipes ON user_custom_recipes FOR SELECT TO authenticated USING (user_id = auth.uid());

  -- private photo bucket for AI recognition
  IF to_regclass('storage.buckets') IS NOT NULL THEN
    INSERT INTO storage.buckets (id, name, public) VALUES ('food-images', 'food-images', false) ON CONFLICT (id) DO NOTHING;
  END IF;
END $$;
