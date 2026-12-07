import pytest

from fitfood.recipe_calculator import Ingredient, RecipeError, calculate

RICE = {"calories_kcal": 360, "protein_g": 7, "fat_g": 0.7, "carbohydrate_g": 80, "fiber_g": 1.3}
OIL = {"calories_kcal": 884, "protein_g": 0, "fat_g": 100, "carbohydrate_g": 0, "fiber_g": 0}
WATER = {"calories_kcal": 0, "protein_g": 0, "fat_g": 0, "carbohydrate_g": 0, "fiber_g": 0}


def test_totals_and_per_100g_use_final_cooked_weight():
    r = calculate([Ingredient("rice", 100, RICE), Ingredient("oil", 10, OIL), Ingredient("water", 200, WATER)],
                  final_weight_g=280, servings=2)
    assert r.totals["calories_kcal"] == pytest.approx(360 + 88.4)
    assert r.per_100g["calories_kcal"] == pytest.approx((360 + 88.4) / 280 * 100, abs=0.01)
    assert r.serving_weight_g == 140
    assert r.per_serving["calories_kcal"] == pytest.approx((360 + 88.4) / 2, abs=0.01)
    assert r.raw_total_weight_g == 310 and r.final_weight_g == 280
    assert r.is_estimated is False


def test_fat_retention_factor():
    r = calculate([Ingredient("rice", 100, RICE), Ingredient("frying oil", 50, OIL, retention_factor=0.4)], final_weight_g=200)
    assert r.totals["fat_g"] == pytest.approx(0.7 + 20)
    assert r.is_estimated


def test_yield_factor_marks_estimate():
    r = calculate([Ingredient("rice", 100, RICE)], yield_factor=2.5)
    assert r.final_weight_g == 250 and r.is_estimated and not r.final_weight_measured


def test_unknown_nutrient_is_not_zero():
    r = calculate([Ingredient("rice", 100, RICE), Ingredient("x", 50, {**RICE, "fiber_g": None})], final_weight_g=300)
    assert r.totals["fiber_g"] is None and r.per_100g["fiber_g"] is None
    assert r.totals["calories_kcal"] is not None
    assert any("fiber_g unknown" in w for w in r.warnings)


def test_cooked_ingredient_warns():
    r = calculate([Ingredient("cooked rice", 300, RICE, preparation_state="boiled")], final_weight_g=300)
    assert any("boiled" in w for w in r.warnings)


def test_requires_final_weight():
    with pytest.raises(RecipeError):
        calculate([Ingredient("rice", 100, RICE)])
    with pytest.raises(RecipeError):
        calculate([])
    with pytest.raises(RecipeError):
        calculate([Ingredient("rice", 0, RICE)], final_weight_g=10)
