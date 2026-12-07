"""Shared, idempotent loader for normalised food records + import logging and rollback.

A record (dict) looks like:
  {
    "source_code": "USDA_SR_LEGACY", "source_record_id": "171688",
    "name_en": ..., "name_uz": ..., "name_ru": ..., "name_translation": "auto",
    "category_code": "fruits", "preparation_state": "raw", "base_food_key": "apple",
    "source_description": ..., "scientific_name": ..., "brand_name": ..., "barcode": ...,
    "is_liquid": False, "data_quality": "B", "confidence": 0.9, "popularity": 0,
    "nutrients": {"energy_kcal": {"amount": 52.0, "source_nutrient_id": "1008", ...}, ...},
    "portions": [{"unit": "piece", "amount": 1, "gram_weight": 182, "label_en": "1 medium", ...}],
    "aliases": [(alias, lang, alias_norm, is_primary, weight)],
  }
Re-running the same import updates changed rows only (content_hash) and never duplicates.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from decimal import Decimal

from psycopg.types.json import Jsonb

from .. import seed
from ..data_validator import has_errors, validate_food, validate_portion
from ..food_normalizer import normalize_brand
from ..nutrient_mapper import BY_CODE, CORE_COLUMNS

ITEM_COLS = ["name_uz", "name_ru", "name_en", "name_translation", "category_id", "description_uz",
             "description_ru", "description_en", "scientific_name", "brand_id", "brand_name", "barcode",
             "preparation_state", "base_food_key", "edible_portion", "is_liquid",
             *CORE_COLUMNS.keys(),
             "source_id", "source_record_id", "source_description", "data_quality", "confidence",
             "import_batch_id", "content_hash"]


@dataclass
class ImportStats:
    read: int = 0
    inserted: int = 0
    updated: int = 0
    skipped: int = 0
    rejected: int = 0
    issues: list = field(default_factory=list)


def _hash(rec: dict) -> str:
    payload = {k: v for k, v in rec.items() if k not in ("popularity",)}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def start_batch(conn, source_code: str, importer: str, dataset_file: str | None, sha: str | None) -> str:
    sid = seed.ids(conn)["source"][source_code]
    return conn.execute(
        """INSERT INTO food_import_logs (source_id, importer, dataset_file, dataset_sha256)
           VALUES (%s,%s,%s,%s) RETURNING id""", (sid, importer, dataset_file, sha)).fetchone()["id"]


def finish_batch(conn, batch_id, stats: ImportStats, status: str = "completed", error: str | None = None):
    conn.execute(
        """UPDATE food_import_logs SET status=%s, finished_at=now(), rows_read=%s, rows_inserted=%s,
                  rows_updated=%s, rows_skipped=%s, rows_rejected=%s, issues=%s, error=%s WHERE id=%s""",
        (status, stats.read, stats.inserted, stats.updated, stats.skipped, stats.rejected,
         Jsonb(stats.issues[:5000]), error, batch_id))


def _brand_id(conn, cache: dict, name: str | None, owner: str | None):
    if not name:
        return None
    n = normalize_brand(name)
    if not n:
        return None
    if n not in cache:
        cache[n] = conn.execute(
            """INSERT INTO food_brands (name, name_norm, owner) VALUES (%s,%s,%s)
               ON CONFLICT (name_norm) DO UPDATE SET owner = COALESCE(food_brands.owner, EXCLUDED.owner)
               RETURNING id""", (name, n, owner)).fetchone()["id"]
    return cache[n]


def load_records(conn, records, batch_id, *, ref: dict | None = None) -> ImportStats:
    ref = ref or seed.ids(conn)
    stats = ImportStats()
    brand_cache: dict = {}
    for rec in records:
        stats.read += 1
        src_code = rec["source_code"]
        rec.setdefault("data_quality", ref["source_quality"][src_code])
        core = {col: (rec["nutrients"].get(code) or {}).get("amount") for col, code in CORE_COLUMNS.items()}
        check = {**rec, **core, "alcohol_g": (rec["nutrients"].get("alcohol_g") or {}).get("amount")}
        issues = validate_food(check)
        if issues:
            stats.issues += [{"record": rec["source_record_id"], **i.as_dict()} for i in issues]
        if has_errors(issues):
            stats.rejected += 1
            continue

        h = _hash(rec)
        row = {c: None for c in ITEM_COLS}
        row.update({k: rec.get(k) for k in ITEM_COLS if k in rec})
        row.update(core)
        row.update({
            "category_id": ref["category"][rec["category_code"]],
            "source_id": ref["source"][src_code],
            "brand_id": _brand_id(conn, brand_cache, rec.get("brand_name"), rec.get("brand_owner")),
            "import_batch_id": batch_id,
            "content_hash": h,
            "name_translation": rec.get("name_translation") or "missing",
            "preparation_state": rec.get("preparation_state") or "unknown",
            "is_liquid": bool(rec.get("is_liquid")),
            "confidence": rec.get("confidence", 1.0),
        })

        prev = conn.execute(
            "SELECT * FROM food_items WHERE source_id=%s AND source_record_id=%s",
            (row["source_id"], row["source_record_id"])).fetchone()
        if prev and prev["content_hash"] == h:
            stats.skipped += 1
            continue

        cols = ", ".join(ITEM_COLS)
        vals = ", ".join(f"%({c})s" for c in ITEM_COLS)
        upd = ", ".join(f"{c}=EXCLUDED.{c}" for c in ITEM_COLS if c not in ("source_id", "source_record_id"))
        food_id = conn.execute(
            f"""INSERT INTO food_items ({cols}, popularity) VALUES ({vals}, %(popularity)s)
                ON CONFLICT (source_id, source_record_id) DO UPDATE SET {upd},
                  popularity = GREATEST(food_items.popularity, EXCLUDED.popularity)
                RETURNING id""",
            {**row, "popularity": rec.get("popularity", 0)}).fetchone()["id"]

        if prev:
            stats.updated += 1
            snapshot = dict(prev)
            for key, table in _CHILD_TABLES.items():
                snapshot[key] = [dict(r) for r in conn.execute(f"SELECT * FROM {table} WHERE food_id=%s", (food_id,))]
            conn.execute("INSERT INTO food_import_changes (batch_id, food_id, action, previous) VALUES (%s,%s,'update',%s)",
                         (batch_id, food_id, Jsonb(json.loads(json.dumps(snapshot, default=_json_default)))))
            conn.execute("DELETE FROM food_nutrients WHERE food_id=%s", (food_id,))
            conn.execute("DELETE FROM food_portions WHERE food_id=%s AND source_id <> %s",
                         (food_id, ref["source"]["USER"]))
            conn.execute("DELETE FROM food_aliases WHERE food_id=%s", (food_id,))
        else:
            stats.inserted += 1
            conn.execute("INSERT INTO food_import_changes (batch_id, food_id, action) VALUES (%s,%s,'insert')",
                         (batch_id, food_id))

        _write_children(conn, food_id, rec, ref, stats)
    return stats


def _write_children(conn, food_id, rec, ref, stats: ImportStats):
    src_id = ref["source"][rec["source_code"]]
    nut_rows = []
    for code, v in rec["nutrients"].items():
        if v is None or v.get("amount") is None or code not in BY_CODE:
            continue
        nut_rows.append((food_id, ref["nutrient"][code], v["amount"], src_id, v.get("source_nutrient_id"),
                         v.get("derivation"), v.get("data_points"), v.get("min_value"), v.get("max_value")))
    if nut_rows:
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO food_nutrients (food_id, nutrient_id, amount_per_100g, source_id, source_nutrient_id,
                                               derivation, data_points, min_value, max_value)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""", nut_rows)

    has_default = False
    for i, p in enumerate(rec.get("portions") or []):
        p_issues = validate_portion(p)
        if has_errors(p_issues):
            stats.issues += [{"record": rec["source_record_id"], "portion": p.get("label_en"), **x.as_dict()} for x in p_issues]
            continue
        is_default = bool(p.get("is_default")) and not has_default
        has_default = has_default or is_default
        conn.execute(
            """INSERT INTO food_portions (food_id, unit, amount, label_uz, label_ru, label_en, size, gram_weight,
                                          source_id, source_record_id, data_quality, is_estimated, is_default, sort_order)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
            (food_id, p["unit"], p.get("amount", 1), p.get("label_uz"), p.get("label_ru"), p.get("label_en"),
             p.get("size"), p["gram_weight"], ref["source"][p.get("source_code", rec["source_code"])],
             p.get("source_record_id"), p.get("data_quality", rec["data_quality"]),
             bool(p.get("is_estimated")), is_default, i))

    if rec.get("aliases"):
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO food_aliases (food_id, alias, lang, alias_norm, is_primary, weight)
                   VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                [(food_id, a, lang, n, prim, w) for a, lang, n, prim, w in rec["aliases"]])

    if rec.get("barcode"):
        conn.execute(
            """INSERT INTO food_barcodes (food_id, barcode, barcode_type, source_id) VALUES (%s,%s,%s,%s)
               ON CONFLICT (barcode) DO NOTHING""",
            (food_id, rec["barcode"], rec.get("barcode_type"), src_id))


_CHILD_TABLES = {"_nutrients": "food_nutrients", "_portions": "food_portions", "_aliases": "food_aliases"}


def _json_default(o):
    if isinstance(o, Decimal):
        return float(o)
    return str(o)


def rollback_batch(conn, batch_id) -> dict:
    """Undo a committed import batch: delete rows it inserted, restore rows it updated."""
    status = conn.execute("SELECT status FROM food_import_logs WHERE id=%s", (batch_id,)).fetchone()
    if not status:
        raise ValueError(f"unknown batch {batch_id}")
    if status["status"] == "rolled_back":
        return {"deleted": 0, "restored": 0, "note": "already rolled back"}
    deleted = conn.execute(
        """DELETE FROM food_items WHERE id IN (
             SELECT food_id FROM food_import_changes WHERE batch_id=%s AND action='insert')""",
        (batch_id,)).rowcount
    restored = 0
    for ch in conn.execute(
            "SELECT food_id, previous FROM food_import_changes WHERE batch_id=%s AND action='update' ORDER BY id DESC",
            (batch_id,)).fetchall():
        prev = ch["previous"]
        sets = ", ".join(f"{c}=%({c})s" for c in ITEM_COLS)
        conn.execute(f"UPDATE food_items SET {sets} WHERE id=%(id)s", {**{c: prev.get(c) for c in ITEM_COLS}, "id": ch["food_id"]})
        for key, table in _CHILD_TABLES.items():
            conn.execute(f"DELETE FROM {table} WHERE food_id=%s", (ch["food_id"],))
            for r in prev.get(key) or []:
                r.pop("created_at", None); r.pop("updated_at", None)
                cols = list(r.keys())
                conn.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('%('+c+')s' for c in cols)})", r)
        restored += 1
    conn.execute("UPDATE food_import_logs SET status='rolled_back' WHERE id=%s", (batch_id,))
    return {"deleted": deleted, "restored": restored}
