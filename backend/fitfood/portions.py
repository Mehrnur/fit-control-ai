"""Quantity → grams → nutrients. A portion is never assumed to be 100 g."""
from __future__ import annotations

from .nutrient_mapper import CORE_COLUMNS


class PortionError(ValueError):
    pass


def grams_for(quantity: float, unit: str, portions: list[dict], portion_id: str | None = None,
              size: str | None = None) -> tuple[float, dict | None]:
    """Return (grams, portion_used). unit 'g' needs no portion; ml needs an ml portion
    (density) unless the food is stored per 100 ml."""
    if quantity is None or quantity <= 0:
        raise PortionError("quantity must be > 0")
    if unit == "g":
        return float(quantity), None
    cands = [p for p in portions if (portion_id and str(p["id"]) == str(portion_id)) or
             (not portion_id and p["unit"] == unit)]
    if size and not portion_id:
        sized = [p for p in cands if (p.get("size") or "") == size]
        cands = sized or cands
    if not cands:
        raise PortionError(f"no '{unit}' measure is defined for this food — choose grams or another measure")
    cands.sort(key=lambda p: (not p.get("is_default"), p.get("is_estimated", False), p.get("sort_order", 0)))
    p = cands[0]
    per_one = float(p["gram_weight"]) / float(p.get("amount") or 1)
    return round(per_one * float(quantity), 2), p


def scale(food: dict, grams: float) -> dict[str, float | None]:
    """Nutrients for `grams` of a food whose values are per 100 g. Unknown stays None."""
    out = {}
    for col in CORE_COLUMNS:
        v = food.get(col)
        out[col] = None if v is None else round(float(v) * grams / 100.0, 2)
    return out
