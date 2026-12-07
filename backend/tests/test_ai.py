from fitfood import ai_recognition
from fitfood.ai_recognition import match_items

DETECTED = [{
    "name_en": "Apple", "name_uz": "Olma", "name_ru": "Яблоко", "category": "fruits", "preparation_state": "raw",
    "grams_min": 150, "grams_best": 180, "grams_max": 210, "confidence": 0.9, "brand_or_label_text": None,
    "fallback_per_100g": {"kcal": 999, "protein_g": 0, "fat_g": 0, "carbohydrate_g": 0}},
    {"name_en": "Unknown exotic dish", "name_uz": "Noma'lum", "name_ru": "Неизвестное", "category": "international_foods",
     "preparation_state": "prepared", "grams_min": 200, "grams_best": 250, "grams_max": 300, "confidence": 0.5,
     "brand_or_label_text": None, "fallback_per_100g": {"kcal": 150, "protein_g": 5, "fat_g": 6, "carbohydrate_g": 18}},
]


def fake_model(_bytes, _mime):
    return {"parsed": {"items": DETECTED, "notes": "test"}, "raw": {"test": True}}


def test_db_match_wins_over_ai_numbers():
    db_apple = {"id": "a", "name_uz": "Olma", "name_en": "Apples", "score": 1.2, "calories_kcal": 50,
                "protein_g": 0.3, "fat_g": 0.2, "carbohydrate_g": 14, "data_quality": "B", "source": "USDA_SR_LEGACY",
                "preparation_state": "raw"}
    items = match_items(DETECTED[:1], lambda q, c: [db_apple])
    it = items[0]
    assert it["matched_food_id"] == "a" and not it["is_ai_estimate"]
    assert it["kcal_min"] == 75.0 and it["kcal_max"] == 105.0       # 50 kcal/100 g × 150..210 g, not the AI's 999


def test_no_match_is_flagged_ai_estimate():
    it = match_items(DETECTED[1:], lambda q, c: [])[0]
    assert it["is_ai_estimate"] and it["data_quality"] == "D" and it["matched_food_id"] is None


def test_nothing_saved_until_confirmed(imported, conn):
    uid = "00000000-0000-0000-0000-000000000001"
    res = ai_recognition.analyze_image(conn, uid, b"img", "image/jpeg", model_call=fake_model)
    assert res["requires_confirmation"] and res["status"] == "pending_confirmation"
    assert res["items"][0]["matched_food_id"] is not None
    n = lambda: conn.execute("SELECT count(*) n FROM food_diary_entries WHERE user_id=%s", (uid,)).fetchone()["n"]
    assert n() == 0
    out = ai_recognition.confirm_analysis(conn, res["analysis_id"], uid, [{"index": 0, "grams": 200}, {"index": 1}], "lunch")
    assert n() == 2 and len(out["saved"]) == 2
    est = conn.execute("""SELECT f.data_quality::text q, s.code FROM food_items f JOIN food_sources s ON s.id=f.source_id
                          WHERE f.id=%s""", (out["saved"][1]["food_id"],)).fetchone()
    assert est["q"] == "D" and est["code"] == "AI_ESTIMATE"
