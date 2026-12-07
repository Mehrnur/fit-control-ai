"""Uzbek Recipe Engine: resolve recipe ingredients to official food records, calculate
nutrition, and store recipes + the resulting dish as a searchable food item.

    python -m fitfood.recipe_engine load            # system recipes from data/uzbek_recipes.json
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal

from psycopg.types.json import Jsonb

from . import seed
from .config import DATA_DIR
from .food_naming import dedupe_aliases
from .recipe_calculator import Ingredient, RecipeResult, calculate

_CORE = ("calories_kcal", "protein_g", "fat_g", "carbohydrate_g", "fiber_g")
_OFFICIAL_ORDER = "CASE s.code WHEN 'USDA_SR_LEGACY' THEN 0 WHEN 'USDA_FOUNDATION' THEN 1 WHEN 'UK_COFID_2021' THEN 2 ELSE 5 END"


class UnresolvedIngredient(LookupError):
    pass


def resolve_ingredient(conn, key: str, state: str | None) -> dict:
    """Best official record for a lexicon base key (+ preparation state)."""
    params = {"key": key, "state": state}
    row = conn.execute(
        f"""SELECT f.*, s.code AS source_code FROM food_items f JOIN food_sources s ON s.id=f.source_id
             WHERE f.base_food_key = %(key)s AND f.is_active AND s.is_official
               AND (%(state)s::text IS NULL OR f.preparation_state::text = %(state)s)
             ORDER BY f.popularity DESC, f.calories_kcal IS NULL, {_OFFICIAL_ORDER}, f.data_quality, f.name_en
             LIMIT 1""", params).fetchone()
    if not row:
        raise UnresolvedIngredient(f"{key} ({state or 'any state'})")
    return row


def _f(v):
    return None if v is None else float(v) if isinstance(v, Decimal) else v


def ingredient_from_food(food: dict, grams: float, name: str, retention: float = 1.0) -> Ingredient:
    return Ingredient(name=name, weight_g=grams, per100={k: _f(food.get(k)) for k in _CORE},
                      retention_factor=retention, preparation_state=food.get("preparation_state"),
                      food_id=str(food["id"]), data_quality=food.get("data_quality"))


def calculate_system_recipe(conn, spec: dict) -> tuple[RecipeResult, list[dict]]:
    ings, foods = [], []
    missing = []
    for it in spec["ingredients"]:
        try:
            food = resolve_ingredient(conn, it["key"], it.get("state"))
        except UnresolvedIngredient as e:
            missing.append(str(e)); continue
        foods.append(food)
        ings.append(ingredient_from_food(food, it["g"], it["name_uz"], it.get("retention", 1.0)))
    if missing:
        raise UnresolvedIngredient(f"{spec['code']}: no official record for " + "; ".join(missing))
    res = calculate(ings, yield_factor=spec["yield_factor_estimate"], serving_weight_g=spec.get("serving_weight_g"),
                    assume_estimated=True)
    res.warnings.insert(0, "Retsept nisbatlari qoralama: yakuniy vazn tortib o‘lchanmagan (taxminiy natija)")
    return res, foods


def store_recipe(conn, spec: dict, res: RecipeResult, foods: list[dict], *, source_code: str = "FIT_RECIPE",
                 owner_user_id=None, category_code: str = "uzbek_foods", is_public: bool = True,
                 final_weight_measured: bool = False) -> dict:
    ref = seed.ids(conn)
    src = ref["source"][source_code]
    quality = "C" if source_code == "FIT_RECIPE" else "D"
    name_uz = f"{spec['name_uz']} ({spec['variant_uz']})" if spec.get("variant_uz") else spec["name_uz"]
    name_ru = f"{spec.get('name_ru')} ({spec['variant_ru']})" if spec.get("variant_ru") else spec.get("name_ru")
    name_en = f"{spec.get('name_en') or spec['name_uz']} ({spec['variant_en']})" if spec.get("variant_en") else (spec.get("name_en") or spec["name_uz"])
    p = res.per_100g
    record_id = spec.get("code") or spec.get("id")

    food_id = conn.execute(
        """INSERT INTO food_items (name_uz, name_ru, name_en, name_translation, category_id, description_uz,
               description_ru, description_en, preparation_state, base_food_key, calories_kcal, protein_g, fat_g,
               carbohydrate_g, fiber_g, source_id, source_record_id, source_description, data_quality, confidence, popularity)
           VALUES (%s,%s,%s,'verified',%s,%s,%s,%s,'prepared',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
           ON CONFLICT (source_id, source_record_id) DO UPDATE SET name_uz=EXCLUDED.name_uz, name_ru=EXCLUDED.name_ru,
               name_en=EXCLUDED.name_en, calories_kcal=EXCLUDED.calories_kcal, protein_g=EXCLUDED.protein_g,
               fat_g=EXCLUDED.fat_g, carbohydrate_g=EXCLUDED.carbohydrate_g, fiber_g=EXCLUDED.fiber_g,
               description_uz=EXCLUDED.description_uz, description_ru=EXCLUDED.description_ru,
               description_en=EXCLUDED.description_en, data_quality=EXCLUDED.data_quality, confidence=EXCLUDED.confidence
           RETURNING id""",
        (name_uz, name_ru, name_en, ref["category"][category_code], spec.get("cooking_method_uz"),
         spec.get("cooking_method_ru"), spec.get("cooking_method_en"), spec.get("dish_key"),
         p["calories_kcal"], p["protein_g"], p["fat_g"], p["carbohydrate_g"], p["fiber_g"], src, record_id,
         "calculated recipe", quality, 0.8 if final_weight_measured else 0.6, 50 if source_code == "FIT_RECIPE" else 0)
    ).fetchone()["id"]

    recipe_id = conn.execute(
        """INSERT INTO food_recipes (food_id, code, dish_key, name_uz, name_ru, name_en, variant_uz, variant_ru, variant_en,
               region, cooking_method_uz, cooking_method_ru, cooking_method_en, owner_user_id, is_public, source_id,
               source_reference, data_quality, is_estimated, estimation_notes)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
           ON CONFLICT (code) DO UPDATE SET food_id=EXCLUDED.food_id, name_uz=EXCLUDED.name_uz, name_ru=EXCLUDED.name_ru,
               name_en=EXCLUDED.name_en, variant_uz=EXCLUDED.variant_uz, variant_ru=EXCLUDED.variant_ru,
               variant_en=EXCLUDED.variant_en, cooking_method_uz=EXCLUDED.cooking_method_uz,
               cooking_method_ru=EXCLUDED.cooking_method_ru, cooking_method_en=EXCLUDED.cooking_method_en,
               is_estimated=EXCLUDED.is_estimated, estimation_notes=EXCLUDED.estimation_notes
           RETURNING id""",
        (food_id, spec.get("code"), spec.get("dish_key") or "custom", spec["name_uz"], spec.get("name_ru"), spec.get("name_en"),
         spec.get("variant_uz"), spec.get("variant_ru"), spec.get("variant_en"), spec.get("region"),
         spec.get("cooking_method_uz"), spec.get("cooking_method_ru"), spec.get("cooking_method_en"),
         owner_user_id, is_public, src, spec.get("source_reference") or "Fit Control draft recipe — verify by weighing",
         quality, res.is_estimated, Jsonb(res.warnings))).fetchone()["id"]

    conn.execute("DELETE FROM recipe_ingredients WHERE recipe_id=%s", (recipe_id,))
    for i, (ing, food) in enumerate(zip(res.ingredients, foods)):
        conn.execute(
            """INSERT INTO recipe_ingredients (recipe_id, food_id, ingredient_name, weight_g, retention_factor, sort_order)
               VALUES (%s,%s,%s,%s,%s,%s)""", (recipe_id, food["id"], ing["name"], ing["weight_g"], ing["retention_factor"], i))
    t = res.totals
    conn.execute(
        """INSERT INTO recipe_yields (recipe_id, raw_total_weight_g, final_weight_g, final_weight_measured, servings,
               serving_weight_g, total_calories_kcal, total_protein_g, total_fat_g, total_carbohydrate_g, total_fiber_g,
               per100_calories_kcal, per100_protein_g, per100_fat_g, per100_carbohydrate_g, per100_fiber_g,
               calculated_at, calculation_warnings)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now(),%s)
           ON CONFLICT (recipe_id) DO UPDATE SET raw_total_weight_g=EXCLUDED.raw_total_weight_g,
               final_weight_g=EXCLUDED.final_weight_g, final_weight_measured=EXCLUDED.final_weight_measured,
               servings=EXCLUDED.servings, serving_weight_g=EXCLUDED.serving_weight_g,
               total_calories_kcal=EXCLUDED.total_calories_kcal, total_protein_g=EXCLUDED.total_protein_g,
               total_fat_g=EXCLUDED.total_fat_g, total_carbohydrate_g=EXCLUDED.total_carbohydrate_g,
               total_fiber_g=EXCLUDED.total_fiber_g, per100_calories_kcal=EXCLUDED.per100_calories_kcal,
               per100_protein_g=EXCLUDED.per100_protein_g, per100_fat_g=EXCLUDED.per100_fat_g,
               per100_carbohydrate_g=EXCLUDED.per100_carbohydrate_g, per100_fiber_g=EXCLUDED.per100_fiber_g,
               calculated_at=now(), calculation_warnings=EXCLUDED.calculation_warnings""",
        (recipe_id, res.raw_total_weight_g, res.final_weight_g, res.final_weight_measured, res.servings,
         res.serving_weight_g, t["calories_kcal"], t["protein_g"], t["fat_g"], t["carbohydrate_g"], t["fiber_g"],
         p["calories_kcal"], p["protein_g"], p["fat_g"], p["carbohydrate_g"], p["fiber_g"], Jsonb(res.warnings)))

    # portions: 1 porsiya, and 1 dona where it makes sense — estimated
    conn.execute("DELETE FROM food_portions WHERE food_id=%s", (food_id,))
    if res.serving_weight_g:
        conn.execute(
            """INSERT INTO food_portions (food_id, unit, amount, label_uz, label_ru, label_en, gram_weight, source_id,
                   data_quality, is_estimated, is_default) VALUES (%s,'serving',1,%s,%s,%s,%s,%s,'C',true,true)""",
            (food_id, f"1 porsiya (~{res.serving_weight_g:g} g)", f"1 порция (~{res.serving_weight_g:g} г)",
             f"1 serving (~{res.serving_weight_g:g} g)", res.serving_weight_g, src))
    if spec.get("piece_weight_g"):
        pw = spec["piece_weight_g"]
        conn.execute(
            """INSERT INTO food_portions (food_id, unit, amount, label_uz, label_ru, label_en, gram_weight, source_id,
                   data_quality, is_estimated) VALUES (%s,'piece',1,%s,%s,%s,%s,%s,'C',true)""",
            (food_id, f"1 dona (~{pw} g)", f"1 шт (~{pw} г)", f"1 piece (~{pw} g)", pw, src))

    conn.execute("DELETE FROM food_aliases WHERE food_id=%s", (food_id,))
    aliases = [(name_uz, "uz", True, 1.0), (name_ru, "ru", True, 1.0), (name_en, "en", True, 1.0),
               (spec["name_uz"], "uz", False, 0.95), (spec.get("name_ru"), "ru", False, 0.95),
               (spec.get("name_en"), "en", False, 0.95)]
    for a, lang, norm, prim, w in dedupe_aliases([x for x in aliases if x[0]]):
        conn.execute("INSERT INTO food_aliases (food_id, alias, lang, alias_norm, is_primary, weight) "
                     "VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", (food_id, a, lang, norm, prim, w))
    return {"recipe_id": str(recipe_id), "food_id": str(food_id)}


def load_system_recipes(conn) -> dict:
    specs = json.loads((DATA_DIR / "uzbek_recipes.json").read_text(encoding="utf-8"))["recipes"]
    done, failed = [], []
    for spec in specs:
        try:
            with conn.transaction():
                res, foods = calculate_system_recipe(conn, spec)
                store_recipe(conn, spec, res, foods)
            done.append(spec["code"])
        except UnresolvedIngredient as e:
            failed.append(str(e))
    return {"loaded": done, "failed": failed}


if __name__ == "__main__":
    from .db import connect
    c = connect()
    out = load_system_recipes(c)
    c.commit()
    print(json.dumps(out, ensure_ascii=False, indent=1))
    sys.exit(1 if out["failed"] else 0)
