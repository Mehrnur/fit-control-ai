import pytest

from fitfood.portions import PortionError, grams_for, scale

APPLE = {"calories_kcal": 52.0, "protein_g": 0.26, "fat_g": 0.17, "carbohydrate_g": 13.8, "fiber_g": None}
PORTIONS = [
    {"id": "p1", "unit": "piece", "amount": 1, "size": "medium", "gram_weight": 182, "is_default": True},
    {"id": "p2", "unit": "piece", "amount": 1, "size": "large", "gram_weight": 223},
    {"id": "p3", "unit": "cup", "amount": 0.5, "gram_weight": 55},
]


def test_100g():
    g, _ = grams_for(100, "g", PORTIONS)
    assert g == 100
    assert scale(APPLE, g)["calories_kcal"] == 52.0


def test_200g():
    g, _ = grams_for(200, "g", PORTIONS)
    s = scale(APPLE, g)
    assert s["calories_kcal"] == 104.0 and s["carbohydrate_g"] == 27.6


def test_piece_uses_food_specific_weight_not_100g():
    g, p = grams_for(1, "piece", PORTIONS)
    assert g == 182 and p["size"] == "medium"
    g, _ = grams_for(2, "piece", PORTIONS, size="large")
    assert g == 446


def test_fractional_amount_portion():
    g, _ = grams_for(1, "cup", PORTIONS)   # 0.5 cup = 55 g → 1 cup = 110 g
    assert g == 110


def test_missing_measure_is_an_error_not_100g():
    with pytest.raises(PortionError):
        grams_for(1, "kosa", PORTIONS)


def test_unknown_nutrient_stays_unknown():
    assert scale(APPLE, 150)["fiber_g"] is None
