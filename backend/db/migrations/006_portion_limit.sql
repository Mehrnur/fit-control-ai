-- Whole produce items (e.g. 1 waxgourd ≈ 5.7 kg in SR Legacy) exceed the original 5 kg cap.
ALTER TABLE food_portions DROP CONSTRAINT IF EXISTS food_portions_gram_weight_check;
ALTER TABLE food_portions ADD CONSTRAINT food_portions_gram_weight_check CHECK (gram_weight > 0 AND gram_weight <= 20000);
