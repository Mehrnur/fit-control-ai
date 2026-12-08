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


def _completeness(r: dict) -> int:
    return sum(r.get(k) is not None for k in ("calories_kcal", "protein_g", "fat_g", "carbohydrate_g"))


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

    # repeated samples of the same food inside one source (e.g. Foundation re-analyses)
    same_name: dict[tuple, list[dict]] = {}
    for it in items:
        same_name.setdefault((it.get("source_id"), normalize(it.get("name_en")), it.get("preparation_state")), []).append(it)
    for group in same_name.values():
        if len(group) < 2:
            continue
        group = sorted(group, key=lambda r: (_QUALITY_RANK.get(r.get("data_quality"), 9), -_completeness(r), str(r["id"])))
        for other in group[1:]:
            if str(other["id"]) not in seen:
                pairs.append(DuplicatePair(str(group[0]["id"]), str(other["id"]), "same_source_same_name", 100.0))
                seen.add(str(other["id"]))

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
    build_catalog(conn)
    return pairs


def build_catalog(conn) -> dict:
    """One visible record per (UZ name, preparation state); the rest become variants of it.
    Untranslated and branded official records are hidden from the consumer catalog."""
    conn.execute("UPDATE food_items SET variant_of_id = NULL, catalog_visible = true "
                 "WHERE variant_of_id IS NOT NULL OR NOT catalog_visible")
    rows = conn.execute(
        """SELECT f.id::text, f.name_uz, f.preparation_state::text AS state, f.data_quality::text, f.popularity,
                  f.name_en, f.brand_id, f.name_translation::text AS tr, f.calories_kcal, f.protein_g, f.fat_g, f.carbohydrate_g, s.code AS source
             FROM food_items f JOIN food_sources s ON s.id = f.source_id
            WHERE f.is_active AND f.duplicate_of_id IS NULL AND s.is_official""").fetchall()
    def shown(r):
        return r["name_uz"] and r["tr"] != "missing" and r["brand_id"] is None
    hidden = [r["id"] for r in rows if not shown(r)]
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        if shown(r):
            groups.setdefault((normalize(r["name_uz"]), r["state"]), []).append(r)
    src_rank = {"FIT_RECIPE": 0, "USDA_SR_LEGACY": 1, "USDA_FOUNDATION": 2, "USDA_FNDDS": 3}
    variants: list[tuple[str, str]] = []
    ambiguous: list[tuple[str, str]] = []   # same name, clearly different food → hidden until named properly
    for g in groups.values():
        if len(g) < 2:
            continue
        g.sort(key=lambda r: (-(r["popularity"] or 0), -_completeness(r), src_rank.get(r["source"], 9),
                              _QUALITY_RANK.get(r["data_quality"], 9), len(r["name_en"]), r["id"]))
        rep = g[0]
        if not (rep["popularity"] or 0) and not all(_similar(rep, v) for v in g[1:]):
            # no reviewed (canonical) record and the members differ: the shared name says too little
            ambiguous += [(rep["id"], v["id"]) for v in g[1:]]
            hidden.append(rep["id"])
            continue
        for v in g[1:]:
            (variants if _similar(rep, v) else ambiguous).append((rep["id"], v["id"]))
    with conn.cursor() as cur:
        cur.executemany("UPDATE food_items SET catalog_visible = false WHERE id = %s", [(i,) for i in hidden])
        cur.executemany("UPDATE food_items SET variant_of_id = %s, catalog_visible = false WHERE id = %s",
                        variants + ambiguous)
    return {"hidden": len(hidden), "variants": len(variants), "ambiguous_hidden": len(ambiguous)}


def _similar(a: dict, b: dict) -> bool:
    """Close enough to be shown as one catalog item (energy within 15 %, macros within 25 % / 2 g)."""
    return (a.get("calories_kcal") is not None and b.get("calories_kcal") is not None
            and _close(a["calories_kcal"], b["calories_kcal"], 0.15, 10)
            and _close(a.get("protein_g"), b.get("protein_g"), 0.25, 2)
            and _close(a.get("fat_g"), b.get("fat_g"), 0.25, 2)
            and _close(a.get("carbohydrate_g"), b.get("carbohydrate_g"), 0.25, 2))
