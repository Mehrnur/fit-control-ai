"""Multilingual food search.

Online: PostgreSQL pg_trgm over food_aliases.alias_norm (GIN index) — UZ/RU/EN names,
synonyms, Cyrillic↔Latin transliteration (via normalize()), partial words and typos.
Offline: the same normalisation + rapidfuzz over a SQLite pack the mobile app downloads.
"""
from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from rapidfuzz import fuzz

from .config import settings
from .food_normalizer import normalize

COOKED_STATES = ("boiled", "steamed", "baked", "roasted", "fried", "deep_fried", "grilled", "broiled",
                 "stewed", "braised", "poached", "scrambled", "microwaved", "cooked", "prepared")


@dataclass
class SearchFilters:
    category: str | None = None          # category code
    brand: str | None = None             # brand name (normalised match)
    state: str | None = None             # 'raw' | 'cooked' | exact preparation_state
    source: str | None = None            # source code
    include_branded: bool = True


_SEARCH_SQL = """
WITH m AS (
  SELECT a.food_id,
         max( greatest(similarity(a.alias_norm, %(q)s), word_similarity(%(q)s, a.alias_norm)) * a.weight
              + CASE WHEN a.alias_norm = %(q)s THEN 0.6
                     WHEN a.alias_norm LIKE %(q_prefix)s THEN 0.35
                     WHEN a.alias_norm LIKE %(q_word)s THEN 0.2 ELSE 0 END ) AS text_score,
         (array_agg(a.alias ORDER BY a.weight DESC))[1] AS matched_alias
    FROM food_aliases a
   WHERE (a.alias_norm %% %(q)s OR %(q)s <%% a.alias_norm OR a.alias_norm LIKE %(q_prefix)s)
   GROUP BY a.food_id
)
SELECT f.id, f.name_uz, f.name_ru, f.name_en, f.preparation_state::text, f.brand_name, f.barcode,
       c.code AS category, f.calories_kcal, f.protein_g, f.fat_g, f.carbohydrate_g, f.fiber_g,
       f.data_quality::text, f.confidence, s.code AS source, f.source_record_id, f.is_liquid,
       m.matched_alias,
       m.text_score
         + ln(1 + f.popularity) / 40.0
         + CASE f.data_quality WHEN 'A' THEN 0.06 WHEN 'B' THEN 0.05 WHEN 'C' THEN 0.02 ELSE 0 END
         + CASE WHEN f.preparation_state = 'raw' THEN 0.02 ELSE 0 END
         - CASE WHEN f.brand_id IS NOT NULL THEN 0.05 ELSE 0 END AS score
  FROM m
  JOIN food_items f ON f.id = m.food_id
  JOIN food_categories c ON c.id = f.category_id
  JOIN food_sources s ON s.id = f.source_id
 WHERE f.is_active AND f.duplicate_of_id IS NULL AND f.catalog_visible
   {filters}
 ORDER BY score DESC, f.popularity DESC, f.name_en
 LIMIT %(limit)s OFFSET %(offset)s
"""


def search(conn, query: str, filters: SearchFilters | None = None, limit: int = 20, offset: int = 0,
           user_id: str | None = None) -> list[dict]:
    q = normalize(query)
    if not q:
        return []
    filters = filters or SearchFilters()
    where, params = [], {"q": q, "q_prefix": q + "%", "q_word": "% " + q + "%", "limit": limit, "offset": offset}
    if filters.category:
        where.append("c.code = %(category)s"); params["category"] = filters.category
    if filters.brand:
        where.append("f.brand_id IN (SELECT id FROM food_brands WHERE name_norm LIKE %(brand)s)")
        params["brand"] = normalize(filters.brand) + "%"
    if filters.state == "raw":
        where.append("f.preparation_state = 'raw'")
    elif filters.state == "cooked":
        where.append("f.preparation_state::text = ANY(%(cooked)s)"); params["cooked"] = list(COOKED_STATES)
    elif filters.state:
        where.append("f.preparation_state::text = %(state)s"); params["state"] = filters.state
    if filters.source:
        where.append("s.code = %(source)s"); params["source"] = filters.source
    if not filters.include_branded:
        where.append("f.brand_id IS NULL")
    # user's private custom foods are visible only to them
    where.append("(NOT EXISTS (SELECT 1 FROM user_custom_foods u WHERE u.food_id = f.id AND u.is_private)"
                 " OR EXISTS (SELECT 1 FROM user_custom_foods u WHERE u.food_id = f.id AND u.user_id::text = %(uid)s))")
    params["uid"] = user_id or ""
    sql = _SEARCH_SQL.format(filters="".join(f"\n   AND {w}" for w in where))
    with conn.transaction():
        conn.execute(f"SET LOCAL pg_trgm.similarity_threshold = {float(settings.search_min_similarity)}")
        conn.execute(f"SET LOCAL pg_trgm.word_similarity_threshold = {float(settings.search_min_similarity) + 0.2}")
        return conn.execute(sql, params).fetchall()


def find_by_barcode(conn, barcode: str) -> dict | None:
    return conn.execute(
        """SELECT f.* FROM food_barcodes b JOIN food_items f ON f.id=b.food_id
            WHERE ltrim(b.barcode,'0') = ltrim(%s,'0') LIMIT 1""", (barcode,)).fetchone()


# ------------------------------------------------------------------ offline pack
OFFLINE_SCHEMA = """
CREATE TABLE foods (id TEXT PRIMARY KEY, name_uz TEXT, name_ru TEXT, name_en TEXT NOT NULL, category TEXT,
  preparation_state TEXT, brand_name TEXT, calories_kcal REAL, protein_g REAL, fat_g REAL, carbohydrate_g REAL,
  fiber_g REAL, sugar_g REAL, data_quality TEXT, source TEXT, popularity INTEGER, is_liquid INTEGER);
CREATE TABLE aliases (food_id TEXT NOT NULL, alias TEXT, lang TEXT, alias_norm TEXT NOT NULL, weight REAL);
CREATE INDEX ix_alias_norm ON aliases(alias_norm);
CREATE TABLE portions (id TEXT PRIMARY KEY, food_id TEXT NOT NULL, unit TEXT, amount REAL, size TEXT,
  label_uz TEXT, label_ru TEXT, label_en TEXT, gram_weight REAL, is_default INTEGER, is_estimated INTEGER);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
"""


def export_offline_pack(conn, path: Path, top_n: int = 3000) -> int:
    """Most-used foods (+ all Uzbek dishes) → SQLite file for the mobile app."""
    foods = conn.execute(
        """SELECT f.id::text, f.name_uz, f.name_ru, f.name_en, c.code AS category, f.preparation_state::text,
                  f.brand_name, f.calories_kcal, f.protein_g, f.fat_g, f.carbohydrate_g, f.fiber_g, f.sugar_g,
                  f.data_quality::text, s.code AS source, f.popularity, f.is_liquid
             FROM food_items f JOIN food_categories c ON c.id=f.category_id JOIN food_sources s ON s.id=f.source_id
            WHERE f.is_active AND f.duplicate_of_id IS NULL AND f.catalog_visible
              AND NOT EXISTS (SELECT 1 FROM user_custom_foods u WHERE u.food_id=f.id)
            ORDER BY (c.code = 'uzbek_foods') DESC, f.popularity DESC, f.data_quality, f.name_en
            LIMIT %s""", (top_n,)).fetchall()
    ids = [f["id"] for f in foods]
    aliases = conn.execute("SELECT food_id::text, alias, lang::text, alias_norm, weight FROM food_aliases WHERE food_id::text = ANY(%s)", (ids,)).fetchall()
    portions = conn.execute(
        """SELECT id::text, food_id::text, unit::text, amount, size, label_uz, label_ru, label_en, gram_weight,
                  is_default, is_estimated FROM food_portions WHERE food_id::text = ANY(%s)""", (ids,)).fetchall()
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.executescript(OFFLINE_SCHEMA)
    num = lambda v: None if v is None else float(v)
    db.executemany("INSERT INTO foods VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   [(f["id"], f["name_uz"], f["name_ru"], f["name_en"], f["category"], f["preparation_state"],
                     f["brand_name"], num(f["calories_kcal"]), num(f["protein_g"]), num(f["fat_g"]),
                     num(f["carbohydrate_g"]), num(f["fiber_g"]), num(f["sugar_g"]), f["data_quality"], f["source"],
                     f["popularity"], int(f["is_liquid"])) for f in foods])
    db.executemany("INSERT INTO aliases VALUES (?,?,?,?,?)",
                   [(a["food_id"], a["alias"], a["lang"], a["alias_norm"], a["weight"]) for a in aliases])
    db.executemany("INSERT INTO portions VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   [(p["id"], p["food_id"], p["unit"], num(p["amount"]), p["size"], p["label_uz"], p["label_ru"],
                     p["label_en"], num(p["gram_weight"]), int(p["is_default"]), int(p["is_estimated"])) for p in portions])
    db.execute("INSERT INTO meta VALUES ('schema_version','1')")
    db.commit()
    db.close()
    return len(foods)


def search_offline(db_path: Path, query: str, limit: int = 20, min_score: float = 60.0) -> list[dict]:
    """Reference offline search (the Flutter app implements the same algorithm in Dart)."""
    q = normalize(query)
    if not q:
        return []
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    rows = db.execute("SELECT a.food_id, a.alias_norm, a.weight, f.popularity FROM aliases a JOIN foods f ON f.id=a.food_id").fetchall()
    best: dict[str, float] = {}
    for r in rows:
        n = r["alias_norm"]
        s = max(fuzz.ratio(q, n), fuzz.partial_ratio(q, n) * 0.9 if len(q) >= 3 else 0)
        if n == q:
            s += 40
        elif n.startswith(q):
            s += 25
        s = s * r["weight"] + math.log1p(r["popularity"]) / 2
        if s >= min_score and s > best.get(r["food_id"], -1):
            best[r["food_id"]] = s
    top = sorted(best.items(), key=lambda kv: -kv[1])[:limit]
    out = []
    for fid, score in top:
        f = dict(db.execute("SELECT * FROM foods WHERE id=?", (fid,)).fetchone())
        f["score"] = round(score, 1)
        out.append(f)
    db.close()
    return out
