"""Automatic quality checks for food records and portions.

Errors block an import row; warnings are stored in the import log / food_verification
so a person can review them.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

MASS_FIELDS_G = ("protein_g", "fat_g", "carbohydrate_g", "fiber_g", "sugar_g",
                 "saturated_fat_g", "trans_fat_g", "water_g")
MG_FIELDS = ("sodium_mg", "potassium_mg", "calcium_mg", "iron_mg", "magnesium_mg", "cholesterol_mg")
# Upper bounds per 100 g that real foods don't exceed (mg). Table salt sodium ≈ 38 760 mg/100 g.
MG_LIMITS = {"sodium_mg": 40000, "potassium_mg": 20000, "calcium_mg": 30000, "iron_mg": 200,
             "magnesium_mg": 2000, "cholesterol_mg": 3500}


@dataclass(frozen=True)
class Issue:
    level: str        # error | warning
    code: str
    message: str

    def as_dict(self) -> dict:
        return {"level": self.level, "code": self.code, "message": self.message}


def _v(rec: dict, k: str):
    v = rec.get(k)
    return None if v is None else float(v)


def validate_food(rec: dict) -> list[Issue]:
    issues: list[Issue] = []
    err = lambda c, m: issues.append(Issue("error", c, m))
    warn = lambda c, m: issues.append(Issue("warning", c, m))

    if not rec.get("source_id") and not rec.get("source_code"):
        err("no_source", "record has no source")
    if not rec.get("source_record_id"):
        err("no_source_record_id", "record has no source identifier")
    if not rec.get("name_en"):
        err("no_name", "record has no English name")

    for k in MASS_FIELDS_G:
        v = _v(rec, k)
        if v is not None and not (0 <= v <= 100):
            err("out_of_range", f"{k}={v} is not possible per 100 g (possible unit error)")
    for k in MG_FIELDS:
        v = _v(rec, k)
        if v is not None and (v < 0 or v > MG_LIMITS[k]):
            err("out_of_range", f"{k}={v} mg per 100 g is outside plausible range (unit error g/mg/µg?)")
    kcal = _v(rec, "calories_kcal")
    if kcal is not None and not (0 <= kcal <= 950):
        err("out_of_range", f"calories_kcal={kcal} per 100 g impossible (pure fat ≈ 900)")

    p, f, c, w = (_v(rec, k) for k in ("protein_g", "fat_g", "carbohydrate_g", "water_g"))
    total = sum(x for x in (p, f, c, w) if x is not None)
    if total > 105:
        err("macro_sum", f"protein+fat+carbohydrate+water = {total:.1f} g > 100 g: not per-100 g data")

    sat = _v(rec, "saturated_fat_g")
    if sat is not None and f is not None and sat > f + 0.5:
        err("sat_gt_fat", f"saturated fat {sat} > total fat {f}")
    sug = _v(rec, "sugar_g")
    if sug is not None and c is not None and sug > c + 0.5:
        # happens in official data (sugars analysed, carbohydrate "by difference") → review, don't drop
        warn("sugar_gt_carb", f"sugars {sug} > carbohydrate {c}")
    fib = _v(rec, "fiber_g")
    if fib is not None and c is not None and fib > c + 0.5 and c > 0:
        # US carbohydrate-by-difference includes fibre
        warn("fiber_gt_carb", f"fiber {fib} > carbohydrate {c}")

    # Energy plausibility (Atwater general factors). Tolerant: fibre/alcohol/polyols shift it.
    if kcal is not None and None not in (p, f, c):
        alcohol = _v(rec, "alcohol_g") or 0.0
        est = 4 * p + 9 * f + 4 * c + 7 * alcohol
        if abs(est - kcal) > max(30.0, 0.2 * max(kcal, est)):
            warn("energy_mismatch", f"kcal {kcal} vs Atwater estimate {est:.0f}")

    if kcal is None:
        warn("no_energy", "energy value unknown")

    # Raw / cooked confusion: name says one thing, state another
    name = (rec.get("name_en") or "").lower()
    state = rec.get("preparation_state")
    if state == "raw" and re.search(r"\b(boiled|fried|baked|roasted|grilled|cooked)\b", name) and "uncooked" not in name:
        warn("prep_conflict", f"state=raw but name says cooked: {rec.get('name_en')}")
    if state not in (None, "raw", "unknown", "frozen", "dried", "not_applicable") and re.search(r"\braw\b", name):
        warn("prep_conflict", f"state={state} but name says raw: {rec.get('name_en')}")

    return issues


def validate_portion(portion: dict, food: dict | None = None) -> list[Issue]:
    issues: list[Issue] = []
    g = portion.get("gram_weight")
    if g is None or float(g) <= 0:
        issues.append(Issue("error", "portion_weight", "portion gram weight must be > 0"))
        return issues
    g = float(g)
    amount = float(portion.get("amount") or 1)
    per_one = g / amount
    unit = portion.get("unit")
    limits = {"tsp": (0.1, 25), "tbsp": (0.2, 60), "cup": (1, 600), "piyola": (1, 700),
              "kosa": (2, 1200), "slice": (1, 700), "piece": (0.1, 20000), "serving": (0.1, 20000),
              "g": (0.99, 1.01), "ml": (0.3, 2.5)}
    lo, hi = limits.get(unit, (0.1, 5000))
    if not (lo <= per_one <= hi):
        issues.append(Issue("error", "portion_implausible", f"1 {unit} = {per_one:.1f} g outside [{lo}, {hi}]"))
    if unit in ("piece", "serving", "slice") and abs(per_one - 100) < 1e-9 and portion.get("is_estimated"):
        issues.append(Issue("warning", "portion_default_100", "portion silently equals 100 g"))
    return issues


def has_errors(issues: list[Issue]) -> bool:
    return any(i.level == "error" for i in issues)
