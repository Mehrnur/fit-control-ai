from fastapi.testclient import TestClient

from fitfood.api.main import app

client = TestClient(app)
UID = {"X-User-Id": "00000000-0000-0000-0000-0000000000aa"}


def test_categories_and_sources(imported):
    cats = client.get("/api/food-categories").json()
    assert len(cats) == 20 and cats[16]["name_uz"] == "O‘zbek taomlari"
    srcs = {s["code"]: s for s in client.get("/api/food-sources").json()}
    assert srcs["USDA_SR_LEGACY"]["license"] == "CC0-1.0"


def test_search_detail_nutrients(imported):
    r = client.get("/api/foods/search", params={"q": "яблоко"}).json()
    fid = r["items"][0]["id"]
    d = client.get(f"/api/foods/{fid}").json()
    assert d["source"] == "USDA_SR_LEGACY" and d["portions"]
    n = client.get(f"/api/foods/{fid}/nutrients", params={"quantity": 1, "unit": "piece"}).json()
    assert n["serving"]["grams"] == 182
    n = client.get(f"/api/foods/{fid}/nutrients", params={"quantity": 200, "unit": "g"}).json()
    assert n["serving"]["core"]["calories_kcal"] == 100.0
    assert client.get(f"/api/foods/{fid}/nutrients", params={"quantity": 1, "unit": "kosa", "size": "x"}).status_code in (200, 422)


def test_custom_food_private_and_validated(imported):
    bad = client.post("/api/foods/custom", headers=UID, json={"name_en": "x", "category": "sweets", "protein_g": 300})
    assert bad.status_code == 422
    ok = client.post("/api/foods/custom", headers=UID, json={"name_en": "Grandma halva", "name_uz": "Buvim holvasi",
                                                             "category": "sweets", "calories_kcal": 500, "fat_g": 30,
                                                             "protein_g": 10, "carbohydrate_g": 50})
    assert ok.status_code == 201 and ok.json()["data_quality"] == "D"
    fid = ok.json()["id"]
    assert client.get(f"/api/foods/{fid}").status_code == 404                  # private to its owner
    assert client.get(f"/api/foods/{fid}", headers=UID).status_code == 200
    v = client.post("/api/foods/verify", headers=UID, json={"food_id": fid}).json()
    assert v["status"] == "pending"


def test_recipe_calculate_and_create(imported):
    rice = client.get("/api/foods/search", params={"q": "guruch", "state": "raw"}).json()["items"][0]["id"]
    body = {"name_uz": "Mening guruchim", "ingredients": [{"food_id": rice, "weight_g": 100}], "final_weight_g": 250, "servings": 1}
    calc = client.post("/api/recipes/calculate", json=body).json()
    assert calc["per_100g"]["calories_kcal"] == 144.0
    created = client.post("/api/recipes", headers=UID, json=body)
    assert created.status_code == 201
    rid = created.json()["recipe_id"]
    assert client.get(f"/api/recipes/{rid}").status_code == 404                # private
    assert client.get(f"/api/recipes/{rid}", headers=UID).json()["yield"]["final_weight_measured"] is True
    assert client.post("/api/recipes/calculate", json={**body, "final_weight_g": None}).status_code == 422


def test_ai_requires_key(imported, monkeypatch):
    r = client.post("/api/foods/ai-recognition", headers=UID, files={"image": ("a.jpg", b"123", "image/jpeg")})
    assert r.status_code == 503   # no OPENAI_API_KEY configured in tests


def test_diary_idempotent_sync_recent_favorites(imported):
    apple = client.get("/api/foods/search", params={"q": "olma"}).json()["items"][0]["id"]
    body = {"client_id": "0b3c3d6e-1111-4222-8333-444455556666", "food_id": apple, "quantity": 2, "unit": "piece",
            "eaten_at": "2026-12-07T08:00:00Z", "meal": "breakfast"}
    r1 = client.post("/api/diary", headers=UID, json=body).json()
    r2 = client.post("/api/diary", headers=UID, json=body).json()
    assert r1["id"] == r2["id"] and r1["grams"] == 364
    d = client.get("/api/diary", headers=UID, params={"date": "2026-12-07"}).json()
    assert len(d["items"]) == 1 and d["totals"]["calories_kcal"] == 182.0
    assert client.post("/api/diary", headers=UID, json={**body, "client_id": None, "unit": "tbsp"}).status_code == 422
    assert client.get("/api/foods/recent", headers=UID).json()[0]["id"] == apple
    client.post("/api/favorites", headers=UID, json={"food_id": apple})
    assert client.get("/api/favorites", headers=UID).json()[0]["id"] == apple


def test_health(imported):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["db"] == "ok"


def test_diary_delete_by_client_id(imported):
    fid = client.get("/api/foods/search", params={"q": "apple"}).json()["items"][0]["id"]
    cid = "11111111-2222-4333-8444-555555555555"
    r = client.post("/api/diary", json={"client_id": cid, "food_id": fid, "quantity": 100, "unit": "g", "meal": "lunch"}, headers=UID)
    assert r.status_code == 201
    assert client.delete(f"/api/diary/{cid}", headers=UID).status_code == 204
    day = client.get("/api/diary", params={"date": "2000-01-01"}, headers=UID)
    assert day.status_code == 200


def test_clean_db_url_handles_pasted_supabase_uri():
    from fitfood.config import clean_db_url
    assert clean_db_url("postgresql://postgres.x:[a,b&c%]@h.pooler.supabase.com:5432/postgres") == \
        "postgresql://postgres.x:a%2Cb%26c%25@h.pooler.supabase.com:5432/postgres"
    assert clean_db_url("postgresql://fit:fit@localhost:5432/fitfood") == "postgresql://fit:fit@localhost:5432/fitfood"
