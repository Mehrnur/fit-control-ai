-- Official tables sometimes report analysed sugars slightly above carbohydrate-by-difference.
-- That is flagged by data_validator as a warning for review, not blocked at the DB level.
ALTER TABLE food_items DROP CONSTRAINT IF EXISTS ck_sugar_le_carb;
