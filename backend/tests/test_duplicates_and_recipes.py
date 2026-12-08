import pytest

from fitfood import duplicate_detector
from fitfood.recipe_engine import calculate_system_recipe, store_recipe


def test_cross_source_duplicate_detection():
    a = {"id": "1", "name_en": "Apples, raw, with skin", "base_food_key": "apple", "preparation_state": "raw",
         "source_id": "usda", "data_quality": "B", "calories_kcal": 52, "protein_g": 0.3, "fat_g": 0.2, "carbohydrate_g": 13.8}
    b = {**a, "id": "2", "name_en": "Apples raw with skin", "source_id": "cofid", "data_quality": "A", "calories_kcal": 53}
    c = {**a, "id": "3", "source_id": "cofid2", "calories_kcal": 90}
    pairs = duplicate_detector.find_duplicates([a, b, c])
    assert len(pairs) == 1 and pairs[0].master_id == "2" and pairs[0].duplicate_id == "1"


def test_same_barcode_is_duplicate():
    a = {"id": "1", "barcode": "04600000000017", "data_quality": "C", "name_en": "x"}
    b = {"id": "2", "barcode": "4600000000017", "data_quality": "D", "name_en": "y"}
    assert duplicate_detector.find_duplicates([a, b])[0].duplicate_id == "2"


def test_system_recipe_from_official_ingredients(imported, conn):
    spec = {"code": "test_osh", "dish_key": "osh", "name_uz": "Osh", "name_ru": "Плов", "name_en": "Plov",
            "variant_uz": "Test", "variant_ru": "Тест", "variant_en": "Test",
            "ingredients": [{"key": "rice_white", "g": 1000, "name_uz": "Guruch", "state": "raw"},
                            {"key": "lamb", "g": 800, "name_uz": "Qo‘y go‘shti", "state": "raw"},
                            {"key": "carrot", "g": 1000, "name_uz": "Sabzi", "state": "raw"},
                            {"key": "onion", "g": 300, "name_uz": "Piyoz", "state": "raw"},
                            {"key": "oil_cottonseed", "g": 300, "name_uz": "Yog‘"},
                            {"key": "salt", "g": 25, "name_uz": "Tuz"},
                            {"key": "water", "g": 1500, "name_uz": "Suv"}],
            "yield_factor_estimate": 0.9, "serving_weight_g": 350, "piece_weight_g": None}
    res, foods = calculate_system_recipe(conn, spec)
    expected_total = 3600 + 0.8 * 2820 + 410 + 120 + 300 * 8.84
    assert res.totals["calories_kcal"] == pytest.approx(expected_total, abs=0.1)
    assert res.final_weight_g == pytest.approx(4925 * 0.9, abs=0.1)
    assert res.is_estimated
    ids = store_recipe(conn, spec, res, foods)
    row = conn.execute("SELECT data_quality::text q, calories_kcal FROM food_items WHERE id=%s", (ids["food_id"],)).fetchone()
    assert row["q"] == "C" and float(row["calories_kcal"]) == pytest.approx(res.per_100g["calories_kcal"], abs=0.01)
    ing = conn.execute("SELECT count(*) n FROM recipe_ingredients WHERE recipe_id=%s", (ids["recipe_id"],)).fetchone()["n"]
    assert ing == 7


def test_same_source_same_name_is_duplicate():
    a = {"id": "1", "name_en": "Milk, whole, 3.25% milkfat", "source_id": "f", "preparation_state": None,
         "data_quality": "A", "calories_kcal": 60, "protein_g": 3.2, "fat_g": 3.3, "carbohydrate_g": 4.6}
    b = {**a, "id": "2", "calories_kcal": None}
    pairs = duplicate_detector.find_duplicates([a, b])
    assert [(p.master_id, p.duplicate_id, p.reason) for p in pairs] == [("1", "2", "same_source_same_name")]


def test_catalog_shows_each_name_once_and_no_english(imported, conn):
    duplicate_detector.run(conn)
    rows = conn.execute("""SELECT name_uz, preparation_state::text AS s FROM food_items
                            WHERE is_active AND duplicate_of_id IS NULL AND catalog_visible""").fetchall()
    keys = [(r["name_uz"].lower(), r["s"]) for r in rows]
    assert rows and len(keys) == len(set(keys))
    assert all(r["name_uz"] for r in rows)


def test_similar_threshold():
    a = {"calories_kcal": 52, "protein_g": 0.3, "fat_g": 0.2, "carbohydrate_g": 13.8}
    assert duplicate_detector._similar(a, {**a, "calories_kcal": 58})
    assert not duplicate_detector._similar(a, {**a, "calories_kcal": 134})
