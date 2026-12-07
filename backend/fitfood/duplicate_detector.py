"""Duplicate detection.

1. Same (source, source_record_id) → never duplicated: imports upsert on that key.
2. Same barcode → same product.
3. Cross-source near-duplicates: same base food + same preparation state + very similar
   name + nutrient vectors that agree. The better-quality record is kept as master; the
   other gets duplicate_of_id (it is kept, not deleted — provenance stays traceable).
"""
from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz

from .food_normalizer import normalize

_QUALITY_RANK = {"A": 0, "B": 1, "C": 2, "D": 3}


@dataclass(frozen=True)
class DuplicatePair:
    master_id: str
    duplicate_id: str
    reason: str
    score: float


def _close(a, b, rel: float, abs_: float) -> bool:
    if a is None or b is None:
        return True  # unknown doesn't contradict
    a, b = float(a), float(b)
    return abs(a - b) <= max(abs_, rel * max(abs(a), abs(b)))


def nutrients_agree(a: dict, b: dict) -> bool:
    known = [k for k in ("calories_kcal", "protein_g", "fat_g", "carbohydrate_g")
             if a.get(k) is not None and b.get(k) is not None]
    if len(known) < 2:
        return False
    return (_close(a.get("calories_kcal"), b.get("calories_kcal"), 0.03, 3)
            and _close(a.get("protein_g"), b.get("protein_g"), 0.05, 0.5)
            and _close(a.get("fat_g"), b.get("fat_g"), 0.05, 0.5)
            and _close(a.get("carbohydrate_g"), b.get("carbohydrate_g"), 0.05, 1.0))


def _master(a: dict, b: dict) -> tuple[dict, dict]:
    ka = (_QUALITY_RANK.get(a.get("data_quality"), 9), -(a.get("popularity") or 0), str(a["id"]))
    kb = (_QUALITY_RANK.get(b.get("data_quality"), 9), -(b.get("popularity") or 0), str(b["id"]))
    return (a, b) if ka <= kb else (b, a)


def find_duplicates(items: list[dict], name_threshold: float = 92.0) -> list[DuplicatePair]:
    """items: dicts with id, name_en, base_food_key, preparation_state, barcode, source_id,
    data_quality and core nutrients. O(n·k) within (base_key, state) blocks."""
    pairs: list[DuplicatePair] = []
    seen: set[str] = set()

    by_barcode: dict[str, list[dict]] = {}
    for it in items:
        if it.get("barcode"):
            by_barcode.setdefault(it["barcode"].lstrip("0"), []).append(it)
    for group in by_barcode.values():
        for other in group[1:]:
            m, d = _master(group[0], other)
            if str(d["id"]) not in seen:
                pairs.append(DuplicatePair(str(m["id"]), str(d["id"]), "same_barcode", 100.0))
                seen.add(str(d["id"]))

    blocks: dict[tuple, list[dict]] = {}
    for it in items:
        if it.get("base_food_key"):
            blocks.setdefault((it["base_food_key"], it.get("preparation_state")), []).append(it)
    for block in blocks.values():
        for i, a in enumerate(block):
            for b in block[i + 1:]:
                if a.get("source_id") == b.get("source_id"):
                    continue  # within one source, distinct ids are distinct foods
                if str(a["id"]) in seen or str(b["id"]) in seen:
                    continue
                score = fuzz.token_sort_ratio(normalize(a.get("name_en")), normalize(b.get("name_en")))
                if score >= name_threshold and nutrients_agree(a, b):
                    m, d = _master(a, b)
                    pairs.append(DuplicatePair(str(m["id"]), str(d["id"]), "cross_source_match", score))
                    seen.add(str(d["id"]))
    return pairs


def run(conn) -> list[DuplicatePair]:
    """Detect duplicates in the DB and mark them (re-computed from scratch each run)."""
    conn.execute("UPDATE food_items SET duplicate_of_id = NULL WHERE duplicate_of_id IS NOT NULL")
    rows = conn.execute(
        """SELECT id, name_en, base_food_key, preparation_state, barcode, source_id::text,
                  data_quality::text, popularity, calories_kcal, protein_g, fat_g, carbohydrate_g
             FROM food_items WHERE is_active AND duplicate_of_id IS NULL"""
    ).fetchall()
    pairs = find_duplicates(rows)
    for p in pairs:
        conn.execute("UPDATE food_items SET duplicate_of_id = %s WHERE id = %s AND id <> %s",
                     (p.master_id, p.duplicate_id, p.master_id))
    return pairs
