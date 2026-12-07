"""AI food recognition (OpenAI Vision, Responses API).

Flow
1. The model only *identifies* foods and estimates grams (range). It is not asked to
   recreate nutrient data for foods we already have.
2. Every detected item is matched against our database (food_search). If a match is good
   enough, nutrients come from that record × estimated grams → kcal range.
3. Only when nothing matches do we use the model's own per-100 g estimate; such items are
   flagged is_ai_estimate=true, data_quality D.
4. Results are stored as food_ai_analyses (status pending_confirmation). Nothing reaches the
   food diary until the user confirms (confirm_analysis).

Needs OPENAI_API_KEY in .env. Model: OPENAI_VISION_MODEL.
"""
from __future__ import annotations

import base64
import hashlib
import json
from typing import Callable

from psycopg.types.json import Jsonb

from . import seed
from .config import settings
from .food_naming import dedupe_aliases
from .food_search import SearchFilters, search

CATEGORY_CODES = ["fruits", "vegetables", "meat", "poultry", "fish", "seafood", "dairy", "eggs", "grains", "bread",
                  "legumes", "nuts", "oils", "drinks", "sweets", "spices", "uzbek_foods", "international_foods",
                  "packaged_products", "fast_food"]
PREP_STATES = ["raw", "boiled", "steamed", "baked", "roasted", "fried", "deep_fried", "grilled", "stewed", "dried",
               "prepared", "unknown"]

RESPONSE_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["items", "notes"],
    "properties": {
        "notes": {"type": "string"},
        "items": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["name_en", "name_uz", "name_ru", "category", "preparation_state", "grams_min", "grams_best",
                         "grams_max", "confidence", "brand_or_label_text", "fallback_per_100g"],
            "properties": {
                "name_en": {"type": "string"}, "name_uz": {"type": "string"}, "name_ru": {"type": "string"},
                "category": {"type": "string", "enum": CATEGORY_CODES},
                "preparation_state": {"type": "string", "enum": PREP_STATES},
                "grams_min": {"type": "number"}, "grams_best": {"type": "number"}, "grams_max": {"type": "number"},
                "confidence": {"type": "number"},
                "brand_or_label_text": {"type": ["string", "null"]},
                "fallback_per_100g": {"type": "object", "additionalProperties": False,
                                      "required": ["kcal", "protein_g", "fat_g", "carbohydrate_g"],
                                      "properties": {k: {"type": "number"} for k in ("kcal", "protein_g", "fat_g", "carbohydrate_g")}},
            }}},
    },
}

PROMPT = (
    "You are a food recognition component of a calorie-tracking app used in Uzbekistan. "
    "Identify every distinct food or drink visible in the photo. Uzbek national dishes are common "
    "(osh/plov, manti, somsa, lag'mon, sho'rva, mastava, norin, shashlik, chuchvara, dimlama, qozon kabob, "
    "dolma, moshxo'rda, beshbarmoq, halim, qovurma, non). For each item give English, Uzbek (Latin) and Russian "
    "names, the category, the preparation state, and an estimated edible weight in grams as min / best / max "
    "using visible plate, bowl, bread or cutlery size for scale. confidence is 0..1 for the identification. "
    "If packaging text or a brand is readable, copy it. fallback_per_100g is only a rough generic estimate "
    "used when our database has no match; the app will prefer its own database. If no food is visible, return "
    "an empty items list and explain in notes."
)


class AIUnavailable(RuntimeError):
    pass


def call_openai(image_bytes: bytes, mime: str = "image/jpeg") -> dict:
    import httpx
    if not settings.openai_api_key:
        raise AIUnavailable("OPENAI_API_KEY is not configured on the backend (.env)")
    b64 = base64.b64encode(image_bytes).decode()
    body = {
        "model": settings.openai_vision_model,
        "input": [{"role": "user", "content": [
            {"type": "input_text", "text": PROMPT},
            {"type": "input_image", "image_url": f"data:{mime};base64,{b64}", "detail": "high"},
        ]}],
        "text": {"format": {"type": "json_schema", "name": "food_recognition", "schema": RESPONSE_SCHEMA, "strict": True}},
    }
    r = httpx.post("https://api.openai.com/v1/responses", json=body, timeout=90,
                   headers={"Authorization": f"Bearer {settings.openai_api_key}"})
    r.raise_for_status()
    data = r.json()
    text = data.get("output_text")
    if not text:
        for out in data.get("output", []):
            for c in out.get("content", []) or []:
                if c.get("type") == "output_text":
                    text = c["text"]
    if not text:
        raise AIUnavailable("model returned no text output")
    return {"parsed": json.loads(text), "raw": data}


def _num(v):
    return None if v is None else float(v)


def match_items(detected: list[dict], search_fn: Callable[[str, str | None], list[dict]],
                min_score: float | None = None) -> list[dict]:
    """Pure matching step (testable without OpenAI). search_fn(query, category) → ranked rows with 'score'."""
    min_score = settings.ai_match_min_score if min_score is None else min_score
    out = []
    for d in detected:
        gmin, gbest, gmax = sorted([max(d["grams_min"], 1), max(d["grams_best"], 1), max(d["grams_max"], 1)])
        best = None
        for q in (d.get("name_uz"), d.get("name_en"), d.get("name_ru")):
            if not q:
                continue
            rows = search_fn(q, None)
            # prefer same preparation state when the top results tie closely
            rows = sorted(rows, key=lambda r: (-(float(r["score"]) + (0.05 if r.get("preparation_state") == d.get("preparation_state") else 0))))
            if rows and float(rows[0]["score"]) >= min_score and (best is None or float(rows[0]["score"]) > float(best["score"])):
                best = rows[0]
        item = {"label_en": d["name_en"], "label_uz": d.get("name_uz"), "label_ru": d.get("name_ru"),
                "category": d["category"], "preparation_state": d.get("preparation_state"),
                "grams_min": round(gmin), "grams_best": round(gbest), "grams_max": round(gmax),
                "identification_confidence": round(float(d.get("confidence", 0)), 2),
                "brand_or_label_text": d.get("brand_or_label_text")}
        if best is not None and best.get("calories_kcal") is not None:
            per100 = {"kcal": _num(best["calories_kcal"]), "protein_g": _num(best.get("protein_g")),
                      "fat_g": _num(best.get("fat_g")), "carbohydrate_g": _num(best.get("carbohydrate_g"))}
            item.update({"matched_food_id": str(best["id"]), "matched_name": best.get("name_uz") or best.get("name_en"),
                         "match_score": round(float(best["score"]), 3), "is_ai_estimate": False,
                         "data_quality": best.get("data_quality"), "source": best.get("source")})
        else:
            per100 = d["fallback_per_100g"]
            item.update({"matched_food_id": None, "is_ai_estimate": True, "data_quality": "D", "source": "AI_ESTIMATE"})
        item["per_100g"] = per100
        for k, v in per100.items():
            item[f"{k}_min"] = None if v is None else round(v * gmin / 100, 1)
            item[f"{k}_best"] = None if v is None else round(v * gbest / 100, 1)
            item[f"{k}_max"] = None if v is None else round(v * gmax / 100, 1)
        # overall confidence: identification × (match quality or AI penalty)
        item["confidence"] = round(item["identification_confidence"] * (min(1.0, item.get("match_score", 0) + 0.2)
                                   if not item["is_ai_estimate"] else 0.5), 2)
        out.append(item)
    return out


def analyze_image(conn, user_id: str, image_bytes: bytes, mime: str = "image/jpeg",
                  model_call: Callable[[bytes, str], dict] = call_openai) -> dict:
    result = model_call(image_bytes, mime)
    detected = result["parsed"].get("items", [])
    items = match_items(detected, lambda q, cat: search(conn, q, SearchFilters(), limit=5, user_id=user_id))
    overall = round(min([i["confidence"] for i in items]), 2) if items else None
    row = conn.execute(
        """INSERT INTO food_ai_analyses (user_id, image_sha256, model, raw_response, detected_items, overall_confidence)
           VALUES (%s,%s,%s,%s,%s,%s) RETURNING id, status::text, created_at""",
        (user_id, hashlib.sha256(image_bytes).hexdigest(), settings.openai_vision_model,
         Jsonb(result.get("raw") or result["parsed"]), Jsonb(items), overall)).fetchone()
    return {"analysis_id": str(row["id"]), "status": row["status"], "items": items,
            "notes": result["parsed"].get("notes"), "overall_confidence": overall,
            "requires_confirmation": True}


def confirm_analysis(conn, analysis_id: str, user_id: str, selections: list[dict], meal: str | None = None) -> dict:
    """selections: [{"index": 0, "grams": 250, "food_id": optional override}] — only these are saved."""
    a = conn.execute("SELECT * FROM food_ai_analyses WHERE id=%s AND user_id=%s", (analysis_id, user_id)).fetchone()
    if not a:
        raise LookupError("analysis not found")
    if a["status"] != "pending_confirmation":
        raise ValueError(f"analysis already {a['status']}")
    items = a["detected_items"]
    ref = seed.ids(conn)
    entries = []
    for sel in selections:
        it = items[sel["index"]]
        grams = float(sel.get("grams") or it["grams_best"])
        food_id = sel.get("food_id") or it.get("matched_food_id")
        if not food_id:
            # user accepted an AI estimate → private custom food, quality D, clearly labelled
            p = it["per_100g"]
            food_id = conn.execute(
                """INSERT INTO food_items (name_uz, name_ru, name_en, name_translation, category_id, preparation_state,
                       calories_kcal, protein_g, fat_g, carbohydrate_g, source_id, source_record_id, data_quality,
                       confidence, description_en)
                   VALUES (%s,%s,%s,'auto',%s,%s,%s,%s,%s,%s,%s,%s,'D',%s,'AI estimate — not from a scientific source')
                   RETURNING id""",
                (it.get("label_uz"), it.get("label_ru"), it["label_en"], ref["category"][it["category"]],
                 it.get("preparation_state") or "unknown", p["kcal"], p["protein_g"], p["fat_g"], p["carbohydrate_g"],
                 ref["source"]["AI_ESTIMATE"], f"{analysis_id}:{sel['index']}", it["confidence"])).fetchone()["id"]
            conn.execute("INSERT INTO user_custom_foods (user_id, food_id) VALUES (%s,%s)", (user_id, food_id))
            for alias, lang, norm, prim, w in dedupe_aliases([(it["label_en"], "en", True, 1.0),
                                                              (it.get("label_uz"), "uz", True, 1.0),
                                                              (it.get("label_ru"), "ru", True, 1.0)]):
                conn.execute("INSERT INTO food_aliases (food_id, alias, lang, alias_norm, is_primary, weight) VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                             (food_id, alias, lang, norm, prim, w))
        f = conn.execute("SELECT calories_kcal, protein_g, fat_g, carbohydrate_g FROM food_items WHERE id=%s", (food_id,)).fetchone()
        sc = lambda v: None if v is None else round(float(v) * grams / 100, 2)
        e = conn.execute(
            """INSERT INTO food_diary_entries (user_id, food_id, meal, quantity, unit, grams, calories_kcal, protein_g,
                   fat_g, carbohydrate_g, ai_analysis_id) VALUES (%s,%s,%s,%s,'g',%s,%s,%s,%s,%s,%s) RETURNING id""",
            (user_id, food_id, meal, grams, grams, sc(f["calories_kcal"]), sc(f["protein_g"]), sc(f["fat_g"]),
             sc(f["carbohydrate_g"]), analysis_id)).fetchone()
        entries.append({"diary_entry_id": str(e["id"]), "food_id": str(food_id), "grams": grams})
    conn.execute("UPDATE food_ai_analyses SET status='confirmed', confirmed_at=now() WHERE id=%s", (analysis_id,))
    return {"analysis_id": analysis_id, "saved": entries}


def reject_analysis(conn, analysis_id: str, user_id: str) -> None:
    conn.execute("UPDATE food_ai_analyses SET status='rejected' WHERE id=%s AND user_id=%s AND status='pending_confirmation'",
                 (analysis_id, user_id))
