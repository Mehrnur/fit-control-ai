"""Map source nutrient ids/units to our nutrient codes, with unit conversion.

Only *definitions* live here (ids, names, units) — never nutrient amounts.
USDA ids are FoodData Central `nutrient.id` values (see nutrient.csv in the FDC download).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class NutrientDef:
    code: str
    name_en: str
    name_uz: str
    name_ru: str
    unit: str                          # canonical unit we store
    usda_ids: tuple[int, ...] = ()     # priority order: first present wins
    food_items_column: str | None = None  # denormalised column on food_items
    sort_order: int = 0
    cofid_columns: tuple[str, ...] = field(default=())


NUTRIENTS: list[NutrientDef] = [
    # Energy: 1008 = Energy (kcal). Foundation Foods often only carry Atwater energies:
    # 2048 = Energy (Atwater Specific Factors), 2047 = Energy (Atwater General Factors).
    NutrientDef("energy_kcal", "Energy", "Energiya", "Энергия", "kcal", (1008, 2048, 2047), "calories_kcal", 1, ("Energy (kcal) (kcal)",)),
    NutrientDef("protein_g", "Protein", "Oqsil", "Белки", "g", (1003,), "protein_g", 2, ("Protein (g)",)),
    NutrientDef("fat_g", "Total fat", "Yog‘", "Жиры", "g", (1004, 1085), "fat_g", 3, ("Fat (g)",)),
    # 1005 = by difference; 1050 = by summation (Foundation)
    NutrientDef("carbohydrate_g", "Carbohydrate", "Uglevod", "Углеводы", "g", (1005, 1050), "carbohydrate_g", 4, ("Carbohydrate (g)",)),
    NutrientDef("fiber_g", "Dietary fiber", "Kletchatka", "Пищевые волокна", "g", (1079,), "fiber_g", 5, ("AOAC fibre (g)",)),
    # 2000 = Sugars, total including NLEA; 1063 = Sugars, Total
    NutrientDef("sugar_g", "Total sugars", "Shakar", "Сахара", "g", (2000, 1063), "sugar_g", 6, ("Total sugars (g)",)),
    NutrientDef("saturated_fat_g", "Saturated fat", "To‘yingan yog‘", "Насыщенные жиры", "g", (1258,), "saturated_fat_g", 7, ("Satd FA /100g fd (g)",)),
    NutrientDef("trans_fat_g", "Trans fat", "Trans yog‘", "Трансжиры", "g", (1257,), "trans_fat_g", 8, ("Trans FAs /100g food (g)",)),
    NutrientDef("monounsaturated_fat_g", "Monounsaturated fat", "Mono-to‘yinmagan yog‘", "Мононенасыщенные жиры", "g", (1292,), None, 9),
    NutrientDef("polyunsaturated_fat_g", "Polyunsaturated fat", "Poli-to‘yinmagan yog‘", "Полиненасыщенные жиры", "g", (1293,), None, 10),
    NutrientDef("cholesterol_mg", "Cholesterol", "Xolesterin", "Холестерин", "mg", (1253,), "cholesterol_mg", 11, ("Cholesterol (mg)",)),
    NutrientDef("sodium_mg", "Sodium", "Natriy", "Натрий", "mg", (1093,), "sodium_mg", 12, ("Sodium (mg)",)),
    NutrientDef("potassium_mg", "Potassium", "Kaliy", "Калий", "mg", (1092,), "potassium_mg", 13, ("Potassium (mg)",)),
    NutrientDef("calcium_mg", "Calcium", "Kalsiy", "Кальций", "mg", (1087,), "calcium_mg", 14, ("Calcium (mg)",)),
    NutrientDef("iron_mg", "Iron", "Temir", "Железо", "mg", (1089,), "iron_mg", 15, ("Iron (mg)",)),
    NutrientDef("magnesium_mg", "Magnesium", "Magniy", "Магний", "mg", (1090,), "magnesium_mg", 16, ("Magnesium (mg)",)),
    NutrientDef("phosphorus_mg", "Phosphorus", "Fosfor", "Фосфор", "mg", (1091,), None, 17, ("Phosphorus (mg)",)),
    NutrientDef("zinc_mg", "Zinc", "Rux", "Цинк", "mg", (1095,), None, 18, ("Zinc (mg)",)),
    NutrientDef("copper_mg", "Copper", "Mis", "Медь", "mg", (1098,), None, 19, ("Copper (mg)",)),
    NutrientDef("manganese_mg", "Manganese", "Marganets", "Марганец", "mg", (1101,), None, 20, ("Manganese (mg)",)),
    NutrientDef("selenium_ug", "Selenium", "Selen", "Селен", "ug", (1103,), None, 21, ("Selenium (µg)",)),
    NutrientDef("water_g", "Water", "Suv", "Вода", "g", (1051,), "water_g", 22, ("Water (g)",)),
    NutrientDef("vitamin_a_rae_ug", "Vitamin A (RAE)", "A vitamini", "Витамин A", "ug", (1106,), None, 30, ("Retinol Equivalent (µg)",)),
    NutrientDef("vitamin_c_mg", "Vitamin C", "C vitamini", "Витамин C", "mg", (1162,), None, 31, ("Vitamin C (mg)",)),
    NutrientDef("vitamin_d_ug", "Vitamin D (D2+D3)", "D vitamini", "Витамин D", "ug", (1114,), None, 32, ("Vitamin D (µg)",)),
    NutrientDef("vitamin_e_mg", "Vitamin E (alpha-tocopherol)", "E vitamini", "Витамин E", "mg", (1109,), None, 33, ("Vitamin E (mg)",)),
    NutrientDef("vitamin_k_ug", "Vitamin K (phylloquinone)", "K vitamini", "Витамин K", "ug", (1185,), None, 34, ("Vitamin K1 (µg)",)),
    NutrientDef("thiamin_mg", "Thiamin (B1)", "B1 vitamini", "Тиамин (B1)", "mg", (1165,), None, 35, ("Thiamin (mg)",)),
    NutrientDef("riboflavin_mg", "Riboflavin (B2)", "B2 vitamini", "Рибофлавин (B2)", "mg", (1166,), None, 36, ("Riboflavin (mg)",)),
    NutrientDef("niacin_mg", "Niacin (B3)", "B3 vitamini", "Ниацин (B3)", "mg", (1167,), None, 37, ("Niacin (mg)",)),
    NutrientDef("vitamin_b6_mg", "Vitamin B6", "B6 vitamini", "Витамин B6", "mg", (1175,), None, 38, ("Vitamin B6 (mg)",)),
    NutrientDef("folate_ug", "Folate, total", "Folat", "Фолаты", "ug", (1177,), None, 39, ("Folate (µg)",)),
    NutrientDef("vitamin_b12_ug", "Vitamin B12", "B12 vitamini", "Витамин B12", "ug", (1178,), None, 40, ("Vitamin B12 (µg)",)),
    NutrientDef("alcohol_g", "Alcohol", "Spirt", "Алкоголь", "g", (1018,), None, 50, ("Alcohol (g)",)),
    NutrientDef("caffeine_mg", "Caffeine", "Kofein", "Кофеин", "mg", (1057,), None, 51),
]

BY_CODE = {n.code: n for n in NUTRIENTS}
CORE_COLUMNS = {n.food_items_column: n.code for n in NUTRIENTS if n.food_items_column}
USDA_ID_TO_CODE: dict[int, str] = {}
for _n in NUTRIENTS:
    for _id in _n.usda_ids:
        USDA_ID_TO_CODE.setdefault(_id, _n.code)

_UNIT_ALIASES = {
    "g": "g", "gm": "g", "gram": "g",
    "mg": "mg",
    "ug": "ug", "µg": "ug", "mcg": "ug", "μg": "ug",
    "kcal": "kcal",
    "kj": "kj",
    "iu": "iu",
}
_TO_GRAMS = {"g": 1.0, "mg": 1e-3, "ug": 1e-6}


class UnitMismatch(ValueError):
    pass


def canonical_unit(unit: str | None) -> str:
    u = (unit or "").strip().lower()
    if u not in _UNIT_ALIASES:
        raise UnitMismatch(f"unknown unit {unit!r}")
    return _UNIT_ALIASES[u]


def convert(amount: float, from_unit: str, to_unit: str) -> float:
    f, t = canonical_unit(from_unit), canonical_unit(to_unit)
    if f == t:
        return amount
    if f in _TO_GRAMS and t in _TO_GRAMS:
        return amount * _TO_GRAMS[f] / _TO_GRAMS[t]
    if f == "kj" and t == "kcal":
        return amount / 4.184
    raise UnitMismatch(f"cannot convert {from_unit} → {to_unit}")


def pick_usda_values(rows: list[dict]) -> dict[str, dict]:
    """rows: [{'nutrient_id': int, 'amount': float|None, 'unit': str, ...}] for ONE food.

    Returns {code: {'amount': float, 'source_nutrient_id': str, ...}} choosing, per code,
    the highest-priority USDA id that has a value. Missing → absent (never 0).
    """
    by_id: dict[int, dict] = {}
    for r in rows:
        if r.get("amount") is None or r["amount"] == "":
            continue
        by_id[int(r["nutrient_id"])] = r
    out: dict[str, dict] = {}
    for n in NUTRIENTS:
        for uid in n.usda_ids:
            r = by_id.get(uid)
            if r is None:
                continue
            amount = float(r["amount"])
            amount = convert(amount, r.get("unit") or n.unit, n.unit)
            derivation = r.get("derivation")
            if -1.0 <= amount < 0 and n.code == "carbohydrate_g":
                # carbohydrate "by difference" can come out slightly negative for meats/fats
                amount, derivation = 0.0, f"negative by-difference value {amount} set to 0"
            out[n.code] = {
                "amount": round(amount, 4),
                "source_nutrient_id": str(uid),
                "data_points": _int(r.get("data_points")),
                "min_value": _float(r.get("min")),
                "max_value": _float(r.get("max")),
                "derivation": derivation,
            }
            break
    return out


def _int(v):
    try:
        return int(float(v)) if v not in (None, "") else None
    except ValueError:
        return None


def _float(v):
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None
