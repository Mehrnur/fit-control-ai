"""Fit Control AI — Food API (FastAPI).

Run:  uvicorn fitfood.api.main:app --reload
Auth: Supabase Auth access token in `Authorization: Bearer <jwt>` (see fitfood/auth.py).
      For local development only, AUTH_DEV_HEADER=true accepts an `X-User-Id: <uuid>` header.
"""
from __future__ import annotations

import tempfile
import uuid
from decimal import Decimal
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from .. import ai_recognition, seed, storage
from ..auth import AuthError, verify_token
from ..config import settings
from ..data_validator import has_errors, validate_food
from ..db import connect
from ..food_naming import dedupe_aliases
from ..food_search import SearchFilters, export_offline_pack, find_by_barcode, search
from ..portions import PortionError, grams_for, scale
from ..recipe_calculator import RecipeError, calculate
from ..recipe_engine import ingredient_from_food, store_recipe

app = FastAPI(title="Fit Control AI — Food API", version="0.1.0")


@app.get("/health")
def health():
    """Liveness + DB check for the hosting platform."""
    try:
        with connect() as conn:
            conn.execute("SELECT 1")
        return {"status": "ok", "db": "ok"}
    except Exception:
        raise HTTPException(503, "database unavailable")


def db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def current_user(authorization: str | None = Header(default=None),
                 x_user_id: str | None = Header(default=None)) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        try:
            return verify_token(authorization[7:].strip()).id
        except AuthError as e:
            raise HTTPException(401, str(e))
    if x_user_id is not None and settings.auth_dev_header:
        try:
            return str(uuid.UUID(x_user_id))
        except ValueError:
            raise HTTPException(400, "X-User-Id must be a UUID")
    return None


def require_user(user: str | None = Depends(current_user)) -> str:
    if not user:
        raise HTTPException(401, "authentication required")
    return user


def _clean(row: dict) -> dict:
    return {k: (float(v) if isinstance(v, Decimal) else str(v) if isinstance(v, uuid.UUID) else v) for k, v in row.items()}


_FOOD_SELECT = """
SELECT f.id, f.name_uz, f.name_ru, f.name_en, f.name_translation::text, c.code AS category, f.description_uz,
       f.description_ru, f.description_en, f.scientific_name, f.brand_name, f.barcode, f.preparation_state::text,
       f.base_food_key, f.edible_portion, f.is_liquid, f.calories_kcal, f.protein_g, f.fat_g, f.carbohydrate_g,
       f.fiber_g, f.sugar_g, f.saturated_fat_g, f.trans_fat_g, f.sodium_mg, f.potassium_mg, f.calcium_mg, f.iron_mg,
       f.magnesium_mg, f.cholesterol_mg, f.water_g, s.code AS source, s.name AS source_name, s.license AS source_license,
       s.attribution AS source_attribution, f.source_record_id, f.data_quality::text, f.confidence, f.duplicate_of_id,
       f.created_at, f.updated_at
  FROM food_items f JOIN food_categories c ON c.id=f.category_id JOIN food_sources s ON s.id=f.source_id
"""


def _visible(conn, food_id: str, user: str | None):
    row = conn.execute(_FOOD_SELECT + " WHERE f.id=%s AND f.is_active", (food_id,)).fetchone()
    if not row:
        raise HTTPException(404, "food not found")
    owner = conn.execute("SELECT user_id::text, is_private FROM user_custom_foods WHERE food_id=%s", (food_id,)).fetchone()
    if owner and owner["is_private"] and owner["user_id"] != user:
        raise HTTPException(404, "food not found")
    return row


def _portions(conn, food_id):
    return conn.execute(
        """SELECT id, unit::text, amount, size, label_uz, label_ru, label_en, gram_weight, data_quality::text,
                  is_estimated, is_default, sort_order FROM food_portions WHERE food_id=%s
            ORDER BY is_default DESC, is_estimated, sort_order""", (food_id,)).fetchall()


# ------------------------------------------------------------------ foods
@app.get("/api/foods")
def list_foods(category: str | None = None, state: str | None = None, source: str | None = None,
               limit: int = Query(50, le=200), offset: int = 0, conn=Depends(db)):
    where, p = ["f.is_active", "f.duplicate_of_id IS NULL", "f.catalog_visible",
                "NOT EXISTS (SELECT 1 FROM user_custom_foods u WHERE u.food_id=f.id AND u.is_private)"], []
    if category:
        where.append("c.code=%s"); p.append(category)
    if state:
        where.append("f.preparation_state::text=%s"); p.append(state)
    if source:
        where.append("s.code=%s"); p.append(source)
    rows = conn.execute(_FOOD_SELECT + " WHERE " + " AND ".join(where) +
                        " ORDER BY f.popularity DESC, f.name_en LIMIT %s OFFSET %s", (*p, limit, offset)).fetchall()
    return {"items": [_clean(r) for r in rows], "limit": limit, "offset": offset}


@app.get("/api/foods/search")
def search_foods(q: str = Query(..., min_length=1), category: str | None = None, brand: str | None = None,
                 state: str | None = Query(None, description="raw | cooked | exact preparation_state"),
                 include_branded: bool = True, limit: int = Query(20, le=100), offset: int = 0,
                 conn=Depends(db), user=Depends(current_user)):
    rows = search(conn, q, SearchFilters(category, brand, state, None, include_branded), limit, offset, user)
    return {"query": q, "items": [_clean(r) for r in rows]}


@app.get("/api/foods/barcode/{barcode}")
def by_barcode(barcode: str, conn=Depends(db)):
    row = find_by_barcode(conn, barcode)
    if not row:
        raise HTTPException(404, "barcode not in database")
    return _clean(_visible(conn, row["id"], None))


@app.get("/api/foods/offline-pack")
def offline_pack(top_n: int = Query(3000, le=20000), conn=Depends(db)):
    path = Path(tempfile.gettempdir()) / f"fitfood_offline_{top_n}.sqlite"
    n = export_offline_pack(conn, path, top_n)
    return FileResponse(path, media_type="application/vnd.sqlite3", filename="fitfood_offline.sqlite",
                        headers={"X-Food-Count": str(n)})


@app.get("/api/foods/recent")
def recent_foods(limit: int = Query(30, le=100), conn=Depends(db), user=Depends(require_user)):
    """Foods the user ate before, most recent first — for quick re-adding."""
    rows = conn.execute(
        """SELECT DISTINCT ON (f.id) f.id, f.name_uz, f.name_ru, f.name_en, f.calories_kcal, d.quantity, d.unit::text,
                  d.grams, d.eaten_at
             FROM food_diary_entries d JOIN food_items f ON f.id=d.food_id
            WHERE d.user_id=%s ORDER BY f.id, d.eaten_at DESC""", (user,)).fetchall()
    rows = sorted(rows, key=lambda r: r["eaten_at"], reverse=True)[:limit]
    return [_clean(r) for r in rows]


@app.get("/api/foods/{food_id}")
def get_food(food_id: uuid.UUID, conn=Depends(db), user=Depends(current_user)):
    row = _visible(conn, str(food_id), user)
    out = _clean(row)
    out["portions"] = [_clean(p) for p in _portions(conn, food_id)]
    out["aliases"] = [_clean(a) for a in conn.execute(
        "SELECT alias, lang::text FROM food_aliases WHERE food_id=%s AND lang <> 'translit' ORDER BY is_primary DESC, weight DESC", (food_id,))]
    variants = conn.execute(
        """SELECT id, name_uz, name_en, preparation_state::text, calories_kcal FROM food_items
            WHERE base_food_key=%s AND id<>%s AND is_active AND duplicate_of_id IS NULL AND catalog_visible
              AND source_id IN (SELECT id FROM food_sources WHERE is_official)
            ORDER BY popularity DESC LIMIT 20""", (row["base_food_key"], food_id)).fetchall() if row["base_food_key"] else []
    out["preparation_variants"] = [_clean(v) for v in variants]
    # other records shown under the same name (cultivars, other samples/sources)
    out["variants"] = [_clean(v) for v in conn.execute(
        """SELECT id, name_en, calories_kcal, protein_g, fat_g, carbohydrate_g, data_quality::text
             FROM food_items WHERE variant_of_id=%s AND is_active ORDER BY name_en""", (food_id,))]
    return out


@app.get("/api/foods/{food_id}/nutrients")
def food_nutrients(food_id: uuid.UUID, quantity: float | None = Query(None, gt=0),
                   unit: str = "g", portion_id: uuid.UUID | None = None, size: str | None = None,
                   conn=Depends(db), user=Depends(current_user)):
    """All nutrients per 100 g (with per-value source). With quantity+unit also the amounts eaten."""
    food = _visible(conn, str(food_id), user)
    rows = conn.execute(
        """SELECT d.code, d.name_uz, d.name_ru, d.name_en, d.unit, n.amount_per_100g, s.code AS source,
                  n.source_nutrient_id, n.derivation, n.data_points
             FROM food_nutrients n JOIN nutrient_definitions d ON d.id=n.nutrient_id JOIN food_sources s ON s.id=n.source_id
            WHERE n.food_id=%s ORDER BY d.sort_order""", (food_id,)).fetchall()
    out = {"food_id": str(food_id), "basis": "per 100 ml" if food["is_liquid"] else "per 100 g",
           "nutrients": [_clean(r) for r in rows],
           "core": {k: _clean(food)[k] for k in ("calories_kcal", "protein_g", "fat_g", "carbohydrate_g", "fiber_g",
                                                 "sugar_g", "saturated_fat_g", "sodium_mg")}}
    if quantity is not None:
        try:
            grams, portion = grams_for(quantity, unit, [_clean(p) for p in _portions(conn, food_id)],
                                       str(portion_id) if portion_id else None, size)
        except PortionError as e:
            raise HTTPException(422, str(e))
        factor = grams / 100
        out["serving"] = {"quantity": quantity, "unit": unit, "grams": grams,
                          "portion": portion, "portion_is_estimated": bool(portion and portion.get("is_estimated")),
                          "core": scale(_clean(food), grams),
                          "nutrients": {r["code"]: round(float(r["amount_per_100g"]) * factor, 3) for r in rows}}
    return out


class CustomFoodIn(BaseModel):
    name_uz: str | None = None
    name_ru: str | None = None
    name_en: str
    category: str
    preparation_state: str = "unknown"
    brand_name: str | None = None
    barcode: str | None = None
    calories_kcal: float | None = None
    protein_g: float | None = None
    fat_g: float | None = None
    carbohydrate_g: float | None = None
    fiber_g: float | None = None
    sugar_g: float | None = None
    saturated_fat_g: float | None = None
    sodium_mg: float | None = None
    from_label: bool = Field(False, description="values copied from a package label")
    portions: list[dict] = []
    is_private: bool = True


@app.post("/api/foods/custom", status_code=201)
def create_custom_food(body: CustomFoodIn, conn=Depends(db), user=Depends(require_user)):
    ref = seed.ids(conn)
    if body.category not in ref["category"]:
        raise HTTPException(422, "unknown category")
    rec = body.model_dump()
    rec.update({"source_code": "USER", "source_record_id": str(uuid.uuid4())})
    issues = validate_food(rec)
    if has_errors(issues):
        raise HTTPException(422, {"issues": [i.as_dict() for i in issues]})
    food_id = conn.execute(
        """INSERT INTO food_items (name_uz, name_ru, name_en, name_translation, category_id, preparation_state, brand_name,
               barcode, calories_kcal, protein_g, fat_g, carbohydrate_g, fiber_g, sugar_g, saturated_fat_g, sodium_mg,
               source_id, source_record_id, data_quality, confidence, description_en)
           VALUES (%s,%s,%s,'verified',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'D',0.5,%s) RETURNING id""",
        (body.name_uz, body.name_ru, body.name_en, ref["category"][body.category], body.preparation_state, body.brand_name,
         body.barcode, body.calories_kcal, body.protein_g, body.fat_g, body.carbohydrate_g, body.fiber_g, body.sugar_g,
         body.saturated_fat_g, body.sodium_mg, ref["source"]["USER"], rec["source_record_id"],
         "user-entered (from package label, unverified)" if body.from_label else "user-entered, unverified")).fetchone()["id"]
    conn.execute("INSERT INTO user_custom_foods (user_id, food_id, is_private) VALUES (%s,%s,%s)", (user, food_id, body.is_private))
    for a, lang, n, prim, w in dedupe_aliases([(body.name_en, "en", True, 1.0), (body.name_uz, "uz", True, 1.0),
                                               (body.name_ru, "ru", True, 1.0)]):
        conn.execute("INSERT INTO food_aliases (food_id, alias, lang, alias_norm, is_primary, weight) VALUES (%s,%s,%s,%s,%s,%s)",
                     (food_id, a, lang, n, prim, w))
    for i, p in enumerate(body.portions):
        conn.execute("""INSERT INTO food_portions (food_id, unit, amount, label_uz, gram_weight, source_id, data_quality, sort_order)
                        VALUES (%s,%s,%s,%s,%s,%s,'D',%s)""",
                     (food_id, p["unit"], p.get("amount", 1), p.get("label_uz"), p["gram_weight"], ref["source"]["USER"], i))
    return {"id": str(food_id), "data_quality": "D", "warnings": [i.as_dict() for i in issues]}


class VerifyIn(BaseModel):
    food_id: uuid.UUID | None = None
    recipe_id: uuid.UUID | None = None
    evidence_url: str | None = None
    comment: str | None = None


@app.post("/api/foods/verify", status_code=201)
def request_verification(body: VerifyIn, conn=Depends(db), user=Depends(require_user)):
    """Run automatic checks and open a verification request for a reviewer."""
    if not body.food_id and not body.recipe_id:
        raise HTTPException(422, "food_id or recipe_id required")
    checks = []
    if body.food_id:
        food = conn.execute("SELECT * FROM food_items WHERE id=%s", (body.food_id,)).fetchone()
        if not food:
            raise HTTPException(404, "food not found")
        checks = [i.as_dict() for i in validate_food(_clean(food))]
        conn.execute("UPDATE user_custom_foods SET submitted_for_verification=true WHERE food_id=%s AND user_id=%s",
                     (body.food_id, user))
    row = conn.execute(
        """INSERT INTO food_verification (food_id, recipe_id, requested_by, check_results, evidence_url, comment)
           VALUES (%s,%s,%s,%s::jsonb,%s,%s) RETURNING id, status::text""",
        (body.food_id, body.recipe_id, user, __import__("json").dumps(checks), body.evidence_url, body.comment)).fetchone()
    return {"verification_id": str(row["id"]), "status": row["status"], "automatic_checks": checks}


# ------------------------------------------------------------------ reference
@app.get("/api/food-categories")
def categories(conn=Depends(db)):
    return [_clean(r) for r in conn.execute(
        """SELECT c.id, c.code, c.name_uz, c.name_ru, c.name_en, c.sort_order,
                  (SELECT count(*) FROM food_items f WHERE f.category_id=c.id AND f.is_active AND f.duplicate_of_id IS NULL AND f.catalog_visible) AS food_count
             FROM food_categories c ORDER BY c.sort_order""")]


@app.get("/api/food-sources")
def sources(conn=Depends(db)):
    return [_clean(r) for r in conn.execute(
        """SELECT s.id, s.code, s.name, s.publisher, s.url, s.version, s.license, s.attribution,
                  s.default_quality::text, s.is_official,
                  (SELECT count(*) FROM food_items f WHERE f.source_id=s.id) AS food_count
             FROM food_sources s ORDER BY s.is_official DESC, s.code""")]


# ------------------------------------------------------------------ recipes
@app.get("/api/recipes")
def list_recipes(dish: str | None = None, mine: bool = False, conn=Depends(db), user=Depends(current_user)):
    where, p = ["(r.is_public OR r.owner_user_id::text = %s)"], [user or ""]
    if dish:
        where.append("r.dish_key=%s"); p.append(dish)
    if mine:
        where.append("r.owner_user_id::text = %s"); p.append(user or "")
    rows = conn.execute(
        f"""SELECT r.id, r.code, r.dish_key, r.name_uz, r.name_ru, r.name_en, r.variant_uz, r.variant_ru, r.variant_en,
                   r.region, r.food_id, r.data_quality::text, r.is_estimated, y.final_weight_g, y.serving_weight_g,
                   y.per100_calories_kcal, y.per100_protein_g, y.per100_fat_g, y.per100_carbohydrate_g
              FROM food_recipes r LEFT JOIN recipe_yields y ON y.recipe_id=r.id
             WHERE {' AND '.join(where)} ORDER BY r.dish_key, r.variant_uz""", p).fetchall()
    return [_clean(r) for r in rows]


@app.get("/api/recipes/{recipe_id}")
def get_recipe(recipe_id: uuid.UUID, conn=Depends(db), user=Depends(current_user)):
    r = conn.execute("SELECT * FROM food_recipes WHERE id=%s AND (is_public OR owner_user_id::text=%s)",
                     (recipe_id, user or "")).fetchone()
    if not r:
        raise HTTPException(404, "recipe not found")
    out = _clean(r)
    out["ingredients"] = [_clean(i) for i in conn.execute(
        """SELECT ri.ingredient_name, ri.weight_g, ri.retention_factor, ri.food_id, f.name_uz, f.name_en,
                  f.preparation_state::text, s.code AS source, f.source_record_id,
                  round(f.calories_kcal * ri.weight_g / 100 * ri.retention_factor, 1) AS calories_kcal,
                  round(f.protein_g * ri.weight_g / 100 * ri.retention_factor, 2) AS protein_g,
                  round(f.fat_g * ri.weight_g / 100 * ri.retention_factor, 2) AS fat_g,
                  round(f.carbohydrate_g * ri.weight_g / 100 * ri.retention_factor, 2) AS carbohydrate_g,
                  round(f.fiber_g * ri.weight_g / 100 * ri.retention_factor, 2) AS fiber_g
             FROM recipe_ingredients ri JOIN food_items f ON f.id=ri.food_id JOIN food_sources s ON s.id=f.source_id
            WHERE ri.recipe_id=%s ORDER BY ri.sort_order""", (recipe_id,))]
    y = conn.execute("SELECT * FROM recipe_yields WHERE recipe_id=%s", (recipe_id,)).fetchone()
    out["yield"] = _clean(y) if y else None
    return out


class RecipeIngredientIn(BaseModel):
    food_id: uuid.UUID
    weight_g: float = Field(gt=0)
    retention_factor: float = Field(1.0, gt=0, le=1)
    name: str | None = None


class RecipeIn(BaseModel):
    name_uz: str
    name_ru: str | None = None
    name_en: str | None = None
    dish_key: str | None = None
    cooking_method_uz: str | None = None
    ingredients: list[RecipeIngredientIn]
    final_weight_g: float | None = Field(None, gt=0, description="weighed cooked weight (best)")
    yield_factor: float | None = Field(None, gt=0, description="cooked/raw ratio if not weighed (approximate)")
    servings: float | None = Field(None, gt=0)
    serving_weight_g: float | None = Field(None, gt=0)
    is_private: bool = True

    @field_validator("ingredients")
    @classmethod
    def not_empty(cls, v):
        if not v:
            raise ValueError("at least one ingredient")
        return v


def _calc(conn, body: RecipeIn, user):
    ings, foods = [], []
    for it in body.ingredients:
        f = conn.execute("SELECT * FROM food_items WHERE id=%s AND is_active", (it.food_id,)).fetchone()
        if not f:
            raise HTTPException(422, f"ingredient food {it.food_id} not found")
        foods.append(f)
        ings.append(ingredient_from_food(f, it.weight_g, it.name or f["name_uz"] or f["name_en"], it.retention_factor))
    try:
        res = calculate(ings, final_weight_g=body.final_weight_g, yield_factor=body.yield_factor,
                        servings=body.servings, serving_weight_g=body.serving_weight_g)
    except RecipeError as e:
        raise HTTPException(422, str(e))
    return res, foods


@app.post("/api/recipes/calculate")
def calculate_recipe(body: RecipeIn, conn=Depends(db), user=Depends(current_user)):
    res, _ = _calc(conn, body, user)
    return res.as_dict()


@app.post("/api/recipes", status_code=201)
def create_recipe(body: RecipeIn, conn=Depends(db), user=Depends(require_user)):
    res, foods = _calc(conn, body, user)
    spec = {"code": f"user:{uuid.uuid4()}", "dish_key": body.dish_key or "custom", "name_uz": body.name_uz,
            "name_ru": body.name_ru, "name_en": body.name_en, "cooking_method_uz": body.cooking_method_uz,
            "source_reference": "user recipe"}
    ids = store_recipe(conn, spec, res, foods, source_code="USER", owner_user_id=user,
                       category_code="uzbek_foods" if body.dish_key else "international_foods",
                       is_public=not body.is_private, final_weight_measured=body.final_weight_g is not None)
    conn.execute("INSERT INTO user_custom_recipes (user_id, recipe_id, is_private) VALUES (%s,%s,%s)",
                 (user, ids["recipe_id"], body.is_private))
    conn.execute("INSERT INTO user_custom_foods (user_id, food_id, is_private) VALUES (%s,%s,%s)",
                 (user, ids["food_id"], body.is_private))
    return {**ids, "result": res.as_dict()}


# ------------------------------------------------------------------ AI recognition
@app.post("/api/foods/ai-recognition")
async def ai_recognition_endpoint(image: UploadFile = File(...), conn=Depends(db), user=Depends(require_user)):
    data = await image.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(413, "image too large (max 15 MB)")
    try:
        out = ai_recognition.analyze_image(conn, user, data, image.content_type or "image/jpeg")
    except ai_recognition.AIUnavailable as e:
        raise HTTPException(503, str(e))
    url = storage.upload_food_image(user, data, image.content_type or "image/jpeg")
    if url:
        conn.execute("UPDATE food_ai_analyses SET image_url=%s WHERE id=%s", (url, out["analysis_id"]))
        out["image_path"] = url
    return out


class ConfirmIn(BaseModel):
    selections: list[dict]
    meal: Literal["breakfast", "lunch", "dinner", "snack"] | None = None


@app.post("/api/foods/ai-recognition/{analysis_id}/confirm")
def ai_confirm(analysis_id: uuid.UUID, body: ConfirmIn, conn=Depends(db), user=Depends(require_user)):
    try:
        return ai_recognition.confirm_analysis(conn, str(analysis_id), user, body.selections, body.meal)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.post("/api/foods/ai-recognition/{analysis_id}/reject", status_code=204)
def ai_reject(analysis_id: uuid.UUID, conn=Depends(db), user=Depends(require_user)):
    ai_recognition.reject_analysis(conn, str(analysis_id), user)


# ------------------------------------------------------------------ diary, favourites, recent
class DiaryIn(BaseModel):
    client_id: uuid.UUID | None = None
    food_id: uuid.UUID
    quantity: float = Field(gt=0)
    unit: str = "g"
    portion_id: uuid.UUID | None = None
    eaten_at: str | None = None
    meal: Literal["breakfast", "lunch", "dinner", "snack"] | None = None


@app.post("/api/diary", status_code=201)
def add_diary(body: DiaryIn, conn=Depends(db), user=Depends(require_user)):
    """Grams are always recomputed on the server from the food's own portions."""
    food = _visible(conn, str(body.food_id), user)
    try:
        grams, portion = grams_for(body.quantity, body.unit, [_clean(p) for p in _portions(conn, body.food_id)],
                                   str(body.portion_id) if body.portion_id else None)
    except PortionError as e:
        raise HTTPException(422, str(e))
    n = scale(_clean(food), grams)
    row = conn.execute(
        """INSERT INTO food_diary_entries (client_id, user_id, food_id, eaten_at, meal, quantity, unit, portion_id, grams,
               calories_kcal, protein_g, fat_g, carbohydrate_g)
           VALUES (%s,%s,%s,COALESCE(%s::timestamptz, now()),%s,%s,%s,%s,%s,%s,%s,%s,%s)
           ON CONFLICT (user_id, client_id) WHERE client_id IS NOT NULL DO UPDATE SET quantity=EXCLUDED.quantity
           RETURNING id""",
        (body.client_id, user, body.food_id, body.eaten_at, body.meal, body.quantity, body.unit,
         portion["id"] if portion else None, grams, n["calories_kcal"], n["protein_g"], n["fat_g"],
         n["carbohydrate_g"])).fetchone()
    conn.execute("UPDATE food_items SET popularity = popularity + 1 WHERE id=%s", (body.food_id,))
    return {"id": str(row["id"]), "grams": grams, **n}


@app.delete("/api/diary/{entry_id}", status_code=204)
def delete_diary(entry_id: uuid.UUID, conn=Depends(db), user=Depends(require_user)):
    """entry_id = the server id or the app's client_id."""
    conn.execute("DELETE FROM food_diary_entries WHERE user_id=%s AND (id=%s OR client_id=%s)", (user, entry_id, entry_id))


@app.get("/api/diary")
def get_diary(date: str = Query(..., description="YYYY-MM-DD (UTC)"), conn=Depends(db), user=Depends(require_user)):
    rows = conn.execute(
        """SELECT d.id, d.client_id, d.food_id, f.name_uz, f.name_ru, f.name_en, d.eaten_at, d.meal, d.quantity,
                  d.unit::text, d.grams, d.calories_kcal, d.protein_g, d.fat_g, d.carbohydrate_g
             FROM food_diary_entries d JOIN food_items f ON f.id=d.food_id
            WHERE d.user_id=%s AND d.eaten_at >= %s::date AND d.eaten_at < %s::date + 1 ORDER BY d.eaten_at""",
        (user, date, date)).fetchall()
    items = [_clean(r) for r in rows]
    tot = lambda k: round(sum(i[k] for i in items if i[k] is not None), 1)
    return {"date": date, "items": items,
            "totals": {k: tot(k) for k in ("calories_kcal", "protein_g", "fat_g", "carbohydrate_g")}}


class FavoriteIn(BaseModel):
    food_id: uuid.UUID
    favorite: bool = True


@app.post("/api/favorites")
def set_favorite(body: FavoriteIn, conn=Depends(db), user=Depends(require_user)):
    _visible(conn, str(body.food_id), user)
    if body.favorite:
        conn.execute("INSERT INTO user_favorite_foods (user_id, food_id) VALUES (%s,%s) ON CONFLICT DO NOTHING", (user, body.food_id))
    else:
        conn.execute("DELETE FROM user_favorite_foods WHERE user_id=%s AND food_id=%s", (user, body.food_id))
    return {"food_id": str(body.food_id), "favorite": body.favorite}


@app.get("/api/favorites")
def list_favorites(conn=Depends(db), user=Depends(require_user)):
    return [_clean(r) for r in conn.execute(
        """SELECT f.id, f.name_uz, f.name_ru, f.name_en, f.calories_kcal, f.protein_g, f.fat_g, f.carbohydrate_g
             FROM user_favorite_foods u JOIN food_items f ON f.id=u.food_id WHERE u.user_id=%s ORDER BY u.created_at DESC""",
        (user,))]
