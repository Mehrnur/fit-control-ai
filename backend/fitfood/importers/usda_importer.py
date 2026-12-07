"""USDA FoodData Central importer.

Two ways in:
  * Bulk CSV (recommended, no API key):  python -m fitfood.importers.usda_importer csv --dir <unzipped dir> --dataset sr_legacy
  * REST API (needs USDA_API_KEY in .env): python -m fitfood.importers.usda_importer api --fdc-ids 171688,170567
                                          python -m fitfood.importers.usda_importer api --query "apple" --data-type "SR Legacy"
Download links: https://fdc.nal.usda.gov/download-datasets  (`download` sub-command lists/fetches them).

FDC data are public domain (CC0 1.0); USDA asks to cite FoodData Central.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from collections import defaultdict
from pathlib import Path

from .. import seed
from ..config import US_CUP_ML, settings
from ..db import connect, migrate
from ..food_naming import dedupe_aliases, name_usda_food
from ..food_normalizer import (detect_preparation_state, map_branded_category, map_usda_category,
                               map_wweia_category)
from ..nutrient_mapper import USDA_ID_TO_CODE, pick_usda_values
from . import loader

csv.field_size_limit(10**8)

DATASETS = {
    # cli name: (food.csv data_type, our source code, confidence)
    "foundation": ("foundation_food", "USDA_FOUNDATION", 0.95),
    "sr_legacy": ("sr_legacy_food", "USDA_SR_LEGACY", 0.90),
    "fndds": ("survey_fndds_food", "USDA_FNDDS", 0.85),
    "branded": ("branded_food", "USDA_BRANDED", 0.75),
}
API_DATA_TYPES = {"Foundation": "foundation", "SR Legacy": "sr_legacy", "Survey (FNDDS)": "fndds", "Branded": "branded"}

# ------------------------------------------------------------------ portions
_SIZE = re.compile(r"\b(extra large|extra small|small|medium|large|jumbo)\b", re.I)
_UNIT_PATTERNS = [
    (re.compile(r"\b(cup|cups)\b", re.I), "cup"),
    (re.compile(r"\b(tbsp|tablespoons?)\b", re.I), "tbsp"),
    (re.compile(r"\b(tsp|teaspoons?)\b", re.I), "tsp"),
    (re.compile(r"\b(slices?)\b", re.I), "slice"),
    (re.compile(r"\b(servings?|portion|package|container|bottle|can|bar|packet)\b", re.I), "serving"),
    (re.compile(r"\b(ml)\b", re.I), "ml"),
    (re.compile(r"\b(oz|fl oz|lb|ounce|pound|g|gram)s?\b", re.I), None),   # weight units: we already store grams
    (re.compile(r"\b(piece|pieces|each|fruit|whole|egg|item|small|medium|large|nlea serving|leaf|stalk|clove|pod|kernel|wing|breast|thigh|drumstick|patty|link|sausage|nut|berry|olive|ring|strip|shrimp)\b", re.I), "piece"),
]


def classify_portion(text: str) -> tuple[str | None, str | None]:
    """'medium (3" dia)' → ('piece', 'medium'); 'cup, chopped' → ('cup', None); '1 oz' → (None, None)."""
    size = _SIZE.search(text or "")
    for rx, unit in _UNIT_PATTERNS:
        if rx.search(text or ""):
            return unit, (size.group(1).lower() if size and unit == "piece" else None)
    return ("piece", size.group(1).lower()) if size else ("serving", None)


def build_portions(raw: list[dict], fdc_id: str, source_code: str) -> list[dict]:
    """raw: [{'amount', 'unit_name', 'portion_description', 'modifier', 'gram_weight', 'seq_num'}]"""
    out: list[dict] = []
    for r in sorted(raw, key=lambda x: (_f(x.get("seq_num")) or 0)):
        g = _f(r.get("gram_weight"))
        amount = _f(r.get("amount")) or 1.0
        if not g or g <= 0 or amount <= 0:
            continue
        unit_name = (r.get("unit_name") or "").strip()
        text = " ".join(t for t in (unit_name if unit_name.lower() != "undetermined" else "",
                                    r.get("portion_description") or "", r.get("modifier") or "") if t).strip()
        if not text or re.fullmatch(r"(quantity not specified)", text, re.I):
            continue
        unit, size = classify_portion(text)
        if unit is None:
            continue
        label = f"{_fmt(amount)} {text}" if not re.match(r"^\d", text) else text
        out.append({"unit": unit, "amount": amount, "size": size, "gram_weight": round(g, 3),
                    "label_en": label, "source_code": source_code, "source_record_id": f"{fdc_id}:{r.get('seq_num') or len(out)}"})
    # default: medium piece > first piece > first slice > first serving
    pref = ([p for p in out if p["unit"] == "piece" and p["size"] == "medium"] or
            [p for p in out if p["unit"] == "piece"] or [p for p in out if p["unit"] in ("slice", "serving")])
    if pref:
        pref[0]["is_default"] = True
    out += derive_household_measures(out, fdc_id)
    return out


def derive_household_measures(portions: list[dict], fdc_id: str) -> list[dict]:
    """piyola / kosa from the USDA cup weight × configured vessel volume (estimated, quality C)."""
    cups = [p for p in portions if p["unit"] == "cup"]
    if not cups:
        return []
    cup = cups[0]
    g_per_ml = cup["gram_weight"] / cup["amount"] / US_CUP_ML
    extra = re.sub(r"^\s*[\d./]+\s*(cups?|cup)\s*,?\s*", "", cup["label_en"], flags=re.I).strip()
    sfx_en = f" ({extra})" if extra else ""
    out = []
    for unit, ml, uz, ru, en in (("piyola", settings.piyola_ml, "1 piyola", "1 пиала", "1 piyola (tea bowl)"),
                                 ("kosa", settings.kosa_ml, "1 kosa", "1 коса (миска)", "1 kosa (bowl)")):
        out.append({"unit": unit, "amount": 1, "gram_weight": round(g_per_ml * ml, 1),
                    "label_uz": f"{uz} (~{int(ml)} ml)", "label_ru": f"{ru} (~{int(ml)} мл)",
                    "label_en": f"{en} ~{int(ml)} ml{sfx_en}", "source_code": "FIT_PORTION_ESTIMATE",
                    "source_record_id": f"{fdc_id}:{unit}", "data_quality": "C", "is_estimated": True})
    return out


# ------------------------------------------------------------------ record building
def make_record(*, fdc_id: str, dataset: str, description: str, usda_category: str | None,
                nutrient_rows: list[dict], portion_rows: list[dict], branded: dict | None = None) -> dict:
    data_type, source_code, confidence = DATASETS[dataset]
    prep = detect_preparation_state(description)
    if dataset == "branded":
        category = map_branded_category((branded or {}).get("branded_food_category"))
    elif dataset == "fndds":
        category = map_wweia_category(usda_category, description)
    else:
        category = map_usda_category(usda_category, description)
    names = name_usda_food(description, prep)
    nutrients = pick_usda_values(nutrient_rows)
    portions = build_portions(portion_rows, fdc_id, source_code)

    rec = {
        "source_code": source_code, "source_record_id": str(fdc_id),
        "source_description": description,
        "name_en": description, "name_uz": names.name_uz, "name_ru": names.name_ru,
        "name_translation": names.status, "category_code": category, "preparation_state": prep,
        "base_food_key": names.base_key, "confidence": confidence,
        "popularity": 100 if names.is_canonical else 0,
        "nutrients": nutrients, "portions": portions,
        "is_liquid": False,
    }
    aliases = list(names.aliases)
    if branded:
        bc = re.sub(r"\D", "", branded.get("gtin_upc") or "")
        rec.update({
            "brand_name": branded.get("brand_name") or branded.get("brand_owner"),
            "brand_owner": branded.get("brand_owner"),
            "barcode": bc if 8 <= len(bc) <= 14 else None,
            "barcode_type": {8: "EAN8", 12: "UPC-A", 13: "EAN13", 14: "GTIN14"}.get(len(bc)),
            "description_en": branded.get("ingredients") or None,
            # FDC normalises branded nutrients per 100 g, or per 100 ml when the serving is in ml
            "is_liquid": (branded.get("serving_size_unit") or "").lower() == "ml",
        })
        if rec["brand_name"]:
            aliases.append((f"{rec['brand_name']} {description}", "en", False, 0.9))
        ss, su = _f(branded.get("serving_size")), (branded.get("serving_size_unit") or "").lower()
        if ss and su in ("g", "ml", "grm", "mlt"):
            hh = branded.get("household_serving_fulltext") or "1 serving"
            # ml serving: grams unknown unless density known; store serving as label weight only for g
            if su in ("g", "grm"):
                rec["portions"].append({"unit": "serving", "amount": 1, "gram_weight": ss,
                                        "label_en": f"{hh} ({_fmt(ss)} g)", "source_code": source_code,
                                        "source_record_id": f"{fdc_id}:serving", "is_default": True})
    rec["aliases"] = dedupe_aliases(aliases)
    return rec


# ------------------------------------------------------------------ CSV reader
def _read_csv(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as fh:
        yield from csv.DictReader(fh)


def iter_csv_records(directory: Path, dataset: str, limit: int | None = None):
    data_type = DATASETS[dataset][0]
    d = _find_dir(directory)
    foods = {r["fdc_id"]: r for r in _read_csv(d / "food.csv") if r["data_type"] == data_type}
    if limit:
        foods = dict(list(foods.items())[:limit])
    print(f"[usda] {len(foods)} {data_type} foods in {d}", file=sys.stderr)

    cats: dict[str, str] = {}
    if (d / "food_category.csv").exists():
        cats = {r["id"]: r["description"] for r in _read_csv(d / "food_category.csv")}
    if dataset == "fndds" and (d / "wweia_food_category.csv").exists():
        cats.update({r["wweia_food_category"]: r["wweia_food_category_description"]
                     for r in _read_csv(d / "wweia_food_category.csv")})
    nut_defs = list(_read_csv(d / "nutrient.csv"))
    units = {r["id"]: r["unit_name"] for r in nut_defs}
    # FNDDS food_nutrient.csv uses the legacy nutrient number (208, 203 …) instead of nutrient.id
    nbr_to_id = {str(r.get("nutrient_nbr") or "").split(".")[0]: r["id"] for r in nut_defs if r.get("nutrient_nbr")}
    deriv = {}
    if (d / "food_nutrient_derivation.csv").exists():
        deriv = {r["id"]: r.get("description") for r in _read_csv(d / "food_nutrient_derivation.csv")}

    wanted = {str(i) for i in USDA_ID_TO_CODE}
    nut: dict[str, list[dict]] = defaultdict(list)
    for r in _read_csv(d / "food_nutrient.csv"):
        nid = r["nutrient_id"]
        if nid not in units and nid in nbr_to_id:
            nid = nbr_to_id[nid]
        if r["fdc_id"] in foods and nid in wanted:
            nut[r["fdc_id"]].append({
                "nutrient_id": nid, "amount": r.get("amount"), "unit": units.get(nid),
                "data_points": r.get("data_points"), "min": r.get("min"), "max": r.get("max"),
                "derivation": deriv.get(r.get("derivation_id") or ""),
            })

    mu = {r["id"]: r["name"] for r in _read_csv(d / "measure_unit.csv")} if (d / "measure_unit.csv").exists() else {}
    por: dict[str, list[dict]] = defaultdict(list)
    if (d / "food_portion.csv").exists():
        for r in _read_csv(d / "food_portion.csv"):
            if r["fdc_id"] in foods:
                por[r["fdc_id"]].append({**r, "unit_name": mu.get(r.get("measure_unit_id") or "", "")})

    branded: dict[str, dict] = {}
    if dataset == "branded":
        for r in _read_csv(d / "branded_food.csv"):
            if r["fdc_id"] in foods:
                branded[r["fdc_id"]] = r

    for fdc_id, f in foods.items():
        yield make_record(fdc_id=fdc_id, dataset=dataset, description=f["description"],
                          usda_category=cats.get(f.get("food_category_id") or ""),
                          nutrient_rows=nut.get(fdc_id, []), portion_rows=por.get(fdc_id, []),
                          branded=branded.get(fdc_id))


def _find_dir(directory: Path) -> Path:
    if (directory / "food.csv").exists():
        return directory
    for p in directory.rglob("food.csv"):
        return p.parent
    raise FileNotFoundError(f"food.csv not found under {directory}")


def _sha_of_dir(directory: Path) -> str:
    d = _find_dir(directory)
    h = hashlib.sha256()
    for name in ("food.csv", "food_nutrient.csv"):
        p = d / name
        h.update(f"{name}:{p.stat().st_size}:{int(p.stat().st_mtime)}".encode())
    return h.hexdigest()


# ------------------------------------------------------------------ API
def api_food_to_record(food: dict) -> dict:
    dataset = API_DATA_TYPES.get(food.get("dataType"))
    if not dataset:
        raise ValueError(f"unsupported dataType {food.get('dataType')}")
    nutrient_rows = []
    for fn in food.get("foodNutrients", []):
        n = fn.get("nutrient") or {}
        if n.get("id") is None:
            continue
        nutrient_rows.append({"nutrient_id": n["id"], "amount": fn.get("amount"), "unit": n.get("unitName"),
                              "data_points": fn.get("dataPoints"), "min": fn.get("min"), "max": fn.get("max"),
                              "derivation": (fn.get("foodNutrientDerivation") or {}).get("description")})
    portion_rows = [{"amount": p.get("amount"), "gram_weight": p.get("gramWeight"), "seq_num": p.get("sequenceNumber"),
                     "unit_name": (p.get("measureUnit") or {}).get("name"),
                     "portion_description": p.get("portionDescription"), "modifier": p.get("modifier")}
                    for p in food.get("foodPortions", [])]
    cat = food.get("foodCategory")
    cat = cat.get("description") if isinstance(cat, dict) else cat
    branded = None
    if dataset == "branded":
        branded = {"brand_owner": food.get("brandOwner"), "brand_name": food.get("brandName"),
                   "gtin_upc": food.get("gtinUpc"), "ingredients": food.get("ingredients"),
                   "serving_size": food.get("servingSize"), "serving_size_unit": food.get("servingSizeUnit"),
                   "household_serving_fulltext": food.get("householdServingFullText"),
                   "branded_food_category": food.get("brandedFoodCategory")}
    return make_record(fdc_id=str(food["fdcId"]), dataset=dataset, description=food["description"],
                       usda_category=cat, nutrient_rows=nutrient_rows, portion_rows=portion_rows, branded=branded)


def api_client():
    import httpx
    if not settings.usda_api_key:
        raise SystemExit("USDA_API_KEY is not set. Get a free key at https://fdc.nal.usda.gov/api-key-signup "
                         "and put it in .env (never commit it).")
    return httpx.Client(base_url=settings.usda_api_base, params={"api_key": settings.usda_api_key}, timeout=60)


def api_fetch_foods(fdc_ids: list[str]) -> list[dict]:
    out = []
    with api_client() as c:
        for i in range(0, len(fdc_ids), 20):
            r = c.post("/foods", json={"fdcIds": [int(x) for x in fdc_ids[i:i + 20]], "format": "full"})
            r.raise_for_status()
            out += r.json()
    return out


def api_search_ids(query: str, data_type: str | None, pages: int = 1) -> list[str]:
    ids = []
    with api_client() as c:
        for page in range(1, pages + 1):
            body = {"query": query, "pageSize": 200, "pageNumber": page}
            if data_type:
                body["dataType"] = [data_type]
            r = c.post("/foods/search", json=body)
            r.raise_for_status()
            ids += [str(f["fdcId"]) for f in r.json().get("foods", [])]
    return ids


def api_lookup_barcode(barcode: str) -> dict | None:
    """Find a Branded food by GTIN/UPC (used when a scanned barcode is not in our DB yet)."""
    with api_client() as c:
        r = c.post("/foods/search", json={"query": barcode, "dataType": ["Branded"], "pageSize": 5})
        r.raise_for_status()
        for f in r.json().get("foods", []):
            if (f.get("gtinUpc") or "").lstrip("0") == barcode.lstrip("0"):
                return api_food_to_record(api_fetch_foods([str(f["fdcId"])])[0])
    return None


# ------------------------------------------------------------------ download helper
def list_download_links() -> list[str]:
    import httpx
    html = httpx.get("https://fdc.nal.usda.gov/download-datasets", timeout=60, follow_redirects=True).text
    return sorted(set(re.findall(r'https?://[^"\']+?\.zip|/fdc-datasets/[^"\']+?\.zip', html)))


# ------------------------------------------------------------------ run
def run_import(records, source_code: str, dataset_file: str | None, sha: str | None, importer="usda_importer") -> dict:
    conn = connect()
    try:
        migrate(conn)
        with conn.transaction():
            seed.seed_reference(conn)
        batch = loader.start_batch(conn, source_code, importer, dataset_file, sha)
        conn.commit()
        try:
            with conn.transaction():
                stats = loader.load_records(conn, records, batch)
                loader.finish_batch(conn, batch, stats)
        except Exception as e:  # the whole batch is rolled back by the transaction
            loader.finish_batch(conn, batch, loader.ImportStats(), "failed", repr(e))
            conn.commit()
            raise
        return {"batch_id": str(batch), "read": stats.read, "inserted": stats.inserted, "updated": stats.updated,
                "skipped": stats.skipped, "rejected": stats.rejected,
                "errors": sum(1 for i in stats.issues if i["level"] == "error"),
                "warnings": sum(1 for i in stats.issues if i["level"] == "warning")}
    finally:
        conn.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("csv"); c.add_argument("--dir", required=True, type=Path)
    c.add_argument("--dataset", required=True, choices=DATASETS); c.add_argument("--limit", type=int)
    a = sub.add_parser("api"); a.add_argument("--fdc-ids"); a.add_argument("--query")
    a.add_argument("--data-type", choices=list(API_DATA_TYPES)); a.add_argument("--pages", type=int, default=1)
    sub.add_parser("download-links")
    r = sub.add_parser("rollback"); r.add_argument("batch_id")
    args = ap.parse_args(argv)

    if args.cmd == "csv":
        recs = iter_csv_records(args.dir, args.dataset, args.limit)
        print(run_import(recs, DATASETS[args.dataset][1], str(args.dir), _sha_of_dir(args.dir)))
    elif args.cmd == "api":
        ids = args.fdc_ids.split(",") if args.fdc_ids else api_search_ids(args.query, args.data_type, args.pages)
        foods = api_fetch_foods(ids)
        by_src = defaultdict(list)
        for f in foods:
            rec = api_food_to_record(f)
            by_src[rec["source_code"]].append(rec)
        for src, recs in by_src.items():
            print(src, run_import(recs, src, "api", None, "usda_importer.api"))
    elif args.cmd == "download-links":
        print("\n".join(list_download_links()))
    elif args.cmd == "rollback":
        conn = connect()
        with conn.transaction():
            print(loader.rollback_batch(conn, args.batch_id))
        conn.close()


def _f(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _fmt(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else f"{x:g}"


if __name__ == "__main__":
    main()
