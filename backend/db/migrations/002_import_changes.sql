-- Row-level change journal so any import batch can be rolled back after it committed.
CREATE TABLE IF NOT EXISTS food_import_changes (
  id          bigserial PRIMARY KEY,
  batch_id    uuid NOT NULL REFERENCES food_import_logs(id) ON DELETE CASCADE,
  food_id     uuid NOT NULL,
  action      text NOT NULL CHECK (action IN ('insert', 'update')),
  previous    jsonb,            -- full food_items row before the update (NULL for insert)
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_food_import_changes_batch ON food_import_changes(batch_id);
