-- Offline-first diary: the mobile app generates the entry id, so re-sending an entry is idempotent.
ALTER TABLE food_diary_entries ADD COLUMN IF NOT EXISTS client_id uuid;
CREATE UNIQUE INDEX IF NOT EXISTS uq_food_diary_client ON food_diary_entries(user_id, client_id) WHERE client_id IS NOT NULL;
