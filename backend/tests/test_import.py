import shutil

from fitfood.importers import loader
from fitfood.importers.usda_importer import iter_csv_records, run_import
from tests.conftest import FIXTURE


def test_first_import_counts(imported):
    sr = imported["sr"]
    assert sr["read"] == 17
    assert sr["rejected"] == 1                  # 'Bad item with impossible protein'
    assert sr["inserted"] == 16


def test_reimport_creates_no_duplicates(imported, conn):
    before = conn.execute("SELECT count(*) n FROM food_items").fetchone()["n"]
    again = run_import(iter_csv_records(FIXTURE, "sr_legacy"), "USDA_SR_LEGACY", "fixture", "x")
    after = conn.execute("SELECT count(*) n FROM food_items").fetchone()["n"]
    assert again["inserted"] == 0 and again["skipped"] == 16
    assert before == after
    dup = conn.execute("""SELECT source_id, source_record_id, count(*) FROM food_items
                          GROUP BY 1,2 HAVING count(*) > 1""").fetchall()
    assert dup == []


def test_source_is_traceable_per_item_and_value(imported, conn):
    row = conn.execute("""SELECT f.source_record_id, s.code, s.license FROM food_items f JOIN food_sources s ON s.id=f.source_id
                          WHERE f.source_record_id='9001'""").fetchone()
    assert row["code"] == "USDA_SR_LEGACY" and row["license"] == "CC0-1.0"
    n = conn.execute("""SELECT d.code, n.source_nutrient_id FROM food_nutrients n JOIN nutrient_definitions d ON d.id=n.nutrient_id
                        JOIN food_items f ON f.id=n.food_id WHERE f.source_record_id='9001' AND d.code='energy_kcal'""").fetchone()
    assert n["source_nutrient_id"] == "1008"
    assert conn.execute("SELECT count(*) n FROM food_items WHERE source_id IS NULL").fetchone()["n"] == 0


def test_unknown_values_stay_null(imported, conn):
    # Foundation apple has no fiber value in the fixture → NULL, not 0
    r = conn.execute("SELECT fiber_g, calories_kcal FROM food_items WHERE source_record_id='8001'").fetchone()
    assert r["fiber_g"] is None and r["calories_kcal"] is not None
    # vitamin D only provided for milk
    vd = conn.execute("""SELECT count(*) n FROM food_nutrients n JOIN nutrient_definitions d ON d.id=n.nutrient_id
                         WHERE d.code='vitamin_d_ug'""").fetchone()["n"]
    assert vd == 1


def test_raw_and_cooked_are_separate_records(imported, conn):
    rows = conn.execute("""SELECT preparation_state::text s, calories_kcal FROM food_items
                           WHERE base_food_key='potato' ORDER BY s""").fetchall()
    assert [r["s"] for r in rows] == ["baked", "boiled", "raw"]
    assert len({r["calories_kcal"] for r in rows}) == 3
    rice = conn.execute("SELECT preparation_state::text s FROM food_items WHERE base_food_key='rice_white' ORDER BY s").fetchall()
    assert [r["s"] for r in rice] == ["cooked", "raw"]


def test_multilingual_names_and_portions(imported, conn):
    apple = conn.execute("SELECT id, name_uz, name_ru, popularity FROM food_items WHERE source_record_id='9001'").fetchone()
    assert apple["name_uz"].startswith("Olma") and apple["name_ru"].startswith("Яблоко")
    ps = conn.execute("SELECT unit::text, size, gram_weight, is_default, is_estimated FROM food_portions WHERE food_id=%s ORDER BY sort_order", (apple["id"],)).fetchall()
    units = {(p["unit"], p["size"]) for p in ps}
    assert ("piece", "medium") in units and ("cup", None) in units and ("piyola", None) in units
    default = [p for p in ps if p["is_default"]][0]
    assert default["size"] == "medium" and float(default["gram_weight"]) == 182
    assert all(p["is_estimated"] for p in ps if p["unit"] in ("piyola", "kosa"))


def test_changed_record_updates_and_rollback_restores(imported, conn, tmp_path):
    d = tmp_path / "csv"
    shutil.copytree(FIXTURE, d)
    fn = d / "food_nutrient.csv"
    fn.write_text(fn.read_text().replace('"9013","1008","40"', '"9013","1008","41"'))
    res = run_import(iter_csv_records(d, "sr_legacy"), "USDA_SR_LEGACY", "fixture-v2", "z")
    assert res["updated"] == 1 and res["inserted"] == 0
    kcal = lambda: float(conn.execute("SELECT calories_kcal FROM food_items WHERE source_record_id='9013'").fetchone()["calories_kcal"])
    conn.rollback()
    assert kcal() == 41
    with conn.transaction():
        out = loader.rollback_batch(conn, res["batch_id"])
    assert out["restored"] == 1
    assert kcal() == 40
    n = conn.execute("""SELECT count(*) n FROM food_nutrients n JOIN food_items f ON f.id=n.food_id
                        WHERE f.source_record_id='9013'""").fetchone()["n"]
    assert n == 7


def test_rollback_of_insert_batch(db_url, conn, tmp_path):
    d = tmp_path / "csv2"
    shutil.copytree(FIXTURE, d)
    (d / "food.csv").write_text((d / "food.csv").read_text() + '"9500","sr_legacy_food","Carrots, baked test","11","2019-04-01"\n')
    res = run_import(iter_csv_records(d, "sr_legacy"), "USDA_SR_LEGACY", "fixture-v3", "w")
    assert res["inserted"] == 1
    with conn.transaction():
        loader.rollback_batch(conn, res["batch_id"])
    assert conn.execute("SELECT count(*) n FROM food_items WHERE source_record_id='9500'").fetchone()["n"] == 0
    assert conn.execute("SELECT status::text s FROM food_import_logs WHERE id=%s", (res["batch_id"],)).fetchone()["s"] == "rolled_back"
