"""UK CoFID 2021 importer (McCance & Widdowson's Composition of Foods Integrated Dataset).

File: "McCance_Widdowsons_Composition_of_Foods_Integrated_Dataset_2021.xlsx" from
https://www.gov.uk/government/publications/composition-of-foods-integrated-dataset-cofid
Licence: Open Government Licence v3.0 — attribution required (see data/sources.json).

    python -m fitfood.importers.cofID_importer --xlsx path/to/CoFID_2021.xlsx [--limit N]

CoFID value conventions:
  N   = nutrient present in significant quantity but no reliable value → NULL (unknown)
  Tr  = trace → stored as 0 with derivation "trace"
  ""  = not measured → NULL
  (x) = estimated value → stored with derivation "estimated"
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

from ..food_naming import dedupe_aliases
from ..food_normalizer import detect_preparation_state
from ..nutrient_mapper import NUTRIENTS
from .usda_importer import run_import

SHEET_HINTS = ("proximates", "inorganics", "vitamins", "fatty acids")

# CoFID food group letter → our category (refined by keywords below)
GROUP_MAP = {"A": "grains", "B": "dairy", "C": "eggs", "D": "vegetables", "F": "fruits", "G": "nuts",
             "H": "spices", "J": "fish", "M": "meat", "O": "oils", "P": "drinks", "Q": "drinks",
             "S": "sweets", "W": "international_foods"}
_POULTRY = re.compile(r"\b(chicken|turkey|duck|goose|poultry)\b", re.I)
_SHELL = re.compile(r"\b(prawns?|shrimps?|crab|lobster|mussels?|oysters?|scallops?|squid|octopus|clams?|cockles?|whelks?)\b", re.I)
_BREAD = re.compile(r"\b(bread|rolls?|chapati|naan|pitta|bagels?|baguette)\b", re.I)
_SWEET = re.compile(r"\b(cake|biscuits?|buns?|pastry|pastries|doughnuts?|muffins?|scones?|pies?)\b", re.I)


def map_cofid_category(group: str, name: str) -> str:
    cat = GROUP_MAP.get((group or "?")[0].upper(), "international_foods")
    if cat == "meat" and _POULTRY.search(name):
        return "poultry"
    if cat == "fish" and _SHELL.search(name):
        return "seafood"
    if cat == "grains" and _BREAD.search(name):
        return "bread"
    if cat == "grains" and _SWEET.search(name):
        return "sweets"
    return cat


def parse_value(v) -> tuple[float | None, str | None]:
    if v is None:
        return None, None
    if isinstance(v, (int, float)):
        return float(v), None
    s = str(v).strip()
    if s in ("", "N", "n/a", "-"):
        return None, None
    if s.lower() == "tr":
        return 0.0, "trace"
    est = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace(",", ".")
    try:
        return float(s), ("estimated" if est else None)
    except ValueError:
        return None, None


def _header_index(rows: list[tuple]) -> int:
    for i, r in enumerate(rows[:10]):
        if r and any(str(c).strip().lower() == "food code" for c in r if c is not None):
            return i
    raise ValueError("'Food Code' header row not found")


def _norm_header(h) -> str:
    return re.sub(r"\s+", " ", str(h or "")).strip().lower()


def read_workbook(path: Path, limit: int | None = None) -> dict[str, dict]:
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    col_to_code = {}
    for n in NUTRIENTS:
        for c in n.cofid_columns:
            col_to_code[_norm_header(c)] = n.code
    foods: dict[str, dict] = {}
    for ws in wb.worksheets:
        if not any(h in ws.title.lower() for h in SHEET_HINTS):
            continue
        rows = list(ws.iter_rows(values_only=True))
        hi = _header_index(rows)
        header = [_norm_header(h) for h in rows[hi]]
        idx = {h: i for i, h in enumerate(header)}
        for r in rows[hi + 1:]:
            code = r[idx["food code"]] if "food code" in idx else None
            if not code or not re.match(r"^\d", str(code).strip()) and not re.match(r"^[0-9A-Z-]+$", str(code).strip()):
                continue
            code = str(code).strip()
            f = foods.setdefault(code, {"code": code, "name": r[idx.get("food name", 1)],
                                        "description": r[idx["description"]] if "description" in idx else None,
                                        "group": r[idx["group"]] if "group" in idx else "",
                                        "nutrients": {}})
            for h, i in idx.items():
                ncode = col_to_code.get(h)
                if not ncode or ncode in f["nutrients"]:
                    continue
                val, deriv = parse_value(r[i] if i < len(r) else None)
                if val is not None:
                    f["nutrients"][ncode] = {"amount": val, "source_nutrient_id": h, "derivation": deriv}
        print(f"[cofid] sheet {ws.title!r}: {len(foods)} foods so far", file=sys.stderr)
    items = list(foods.items())
    return dict(items[:limit]) if limit else dict(items)


def to_record(f: dict) -> dict:
    name = str(f["name"]).strip()
    return {
        "source_code": "UK_COFID_2021", "source_record_id": f["code"], "source_description": name,
        "name_en": name, "name_uz": None, "name_ru": None, "name_translation": "missing",
        "description_en": f.get("description"), "category_code": map_cofid_category(str(f.get("group") or ""), name),
        "preparation_state": detect_preparation_state(name), "base_food_key": None, "confidence": 0.9,
        "nutrients": f["nutrients"], "portions": [],
        "aliases": dedupe_aliases([(name, "en", True, 1.0)]),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--xlsx", required=True, type=Path)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args(argv)
    sha = hashlib.sha256(a.xlsx.read_bytes()).hexdigest()
    recs = (to_record(f) for f in read_workbook(a.xlsx, a.limit).values())
    print(run_import(recs, "UK_COFID_2021", a.xlsx.name, sha, "cofID_importer"))


if __name__ == "__main__":
    main()
