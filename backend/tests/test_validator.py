from fitfood.data_validator import has_errors, validate_food, validate_portion

OK = {"source_code": "USDA_SR_LEGACY", "source_record_id": "1", "name_en": "Apples, raw",
      "calories_kcal": 52, "protein_g": 0.3, "fat_g": 0.2, "carbohydrate_g": 13.8, "water_g": 85.6,
      "preparation_state": "raw"}


def test_valid_record():
    assert not has_errors(validate_food(OK))


def test_source_required():
    issues = validate_food({**OK, "source_code": None, "source_record_id": None})
    assert {i.code for i in issues} >= {"no_source", "no_source_record_id"}


def test_not_per_100g():
    assert has_errors(validate_food({**OK, "protein_g": 150}))
    assert has_errors(validate_food({**OK, "protein_g": 40, "carbohydrate_g": 60, "water_g": 30}))


def test_unit_errors():
    assert has_errors(validate_food({**OK, "sodium_mg": 500000}))     # g→mg twice
    assert has_errors(validate_food({**OK, "calories_kcal": 2200}))   # kJ stored as kcal


def test_raw_cooked_confusion():
    issues = validate_food({**OK, "name_en": "Potatoes, boiled", "preparation_state": "raw"})
    assert any(i.code == "prep_conflict" for i in issues)


def test_nutrient_consistency():
    assert has_errors(validate_food({**OK, "saturated_fat_g": 5}))
    assert any(i.code == "sugar_gt_carb" for i in validate_food({**OK, "sugar_g": 20}))


def test_portions():
    assert has_errors(validate_portion({"unit": "tsp", "amount": 1, "gram_weight": 300}))
    assert not has_errors(validate_portion({"unit": "piece", "amount": 1, "gram_weight": 182}))
    assert has_errors(validate_portion({"unit": "piece", "amount": 1, "gram_weight": 0}))
