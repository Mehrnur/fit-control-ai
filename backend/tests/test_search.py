from fitfood.food_search import SearchFilters, export_offline_pack, search, search_offline


def _top(conn, q, **kw):
    rows = search(conn, q, SearchFilters(**kw))
    return rows[0] if rows else None


def test_same_food_in_three_languages(imported, conn):
    ids = {_top(conn, q)["source_record_id"] for q in ("Olma", "яблоко", "apple")}
    assert ids == {"9001"}
    ids = {_top(conn, q)["source_record_id"] for q in ("Pomidor", "помидор", "tomato")}
    assert ids == {"9004"}


def test_typo_partial_and_translit(imported, conn):
    assert _top(conn, "pomidr")["source_record_id"] == "9004"          # typo
    assert _top(conn, "kartosh")["name_en"].startswith("Potatoes")      # partial
    assert _top(conn, "картошка")["name_en"].startswith("Potatoes")     # RU synonym
    assert _top(conn, "sabzi")["source_record_id"] == "9012"
    assert _top(conn, "сабзи")["source_record_id"] == "9012"            # Cyrillic of Uzbek word


def test_filters(imported, conn):
    rows = search(conn, "kartoshka", SearchFilters(state="cooked"))
    assert rows and all(r["preparation_state"] in ("boiled", "baked") for r in rows)
    rows = search(conn, "kartoshka", SearchFilters(state="raw"))
    assert rows and all(r["preparation_state"] == "raw" for r in rows)
    assert all(r["category"] == "fruits" for r in search(conn, "olma", SearchFilters(category="fruits")))


def test_offline_pack_search(imported, conn, tmp_path):
    p = tmp_path / "pack.sqlite"
    n = export_offline_pack(conn, p, 100)
    assert n >= 16
    for q in ("olma", "яблоко", "apple", "pomidr"):
        res = search_offline(p, q)
        assert res, q
    assert search_offline(p, "яблоко")[0]["name_en"].startswith("Apples")
    assert search_offline(p, "pomidr")[0]["name_en"].startswith("Tomatoes")
