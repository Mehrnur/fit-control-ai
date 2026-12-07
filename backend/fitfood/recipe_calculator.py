"""Recipe nutrition calculator (pure functions, no DB).

    total_X        = Σ ingredient_X_per100 × weight_g / 100 × retention_factor
    X_per_100g     = total_X / final_cooked_weight_g × 100
    X_per_serving  = X_per_100g × serving_weight_g / 100

Rules
* Ingredient weights are in the state of the referenced food (raw rice → use a *raw rice* record).
  The final cooked weight is a separate number; raw and cooked weights are never mixed.
* Water lost or gained during cooking only changes the final weight, so it is reflected
  automatically via final_cooked_weight_g.
* retention_factor (0–1] lets you say that only part of an ingredient ends up in the dish
  (e.g. frying oil left in the pan: 0.7).
* If final weight is not measured it can be estimated with yield_factor (cooked/raw) — the
  result is then flagged approximate.
* An ingredient with an unknown value for a nutrient makes that nutrient's total unknown
  (None) — it is never silently treated as 0.
"""
from __future__ import annotations

from dataclasses import dataclass, field

NUTRIENT_KEYS = ("calories_kcal", "protein_g", "fat_g", "carbohydrate_g", "fiber_g")


class RecipeError(ValueError):
    pass


@dataclass
class Ingredient:
    name: str
    weight_g: float
    per100: dict[str, float | None]      # nutrient values per 100 g of the food *as weighed*
    retention_factor: float = 1.0
    preparation_state: str | None = None
    food_id: str | None = None
    data_quality: str | None = None

    def contribution(self, key: str) -> float | None:
        v = self.per100.get(key)
        if v is None:
            return None
        return float(v) * self.weight_g / 100.0 * self.retention_factor


@dataclass
class RecipeResult:
    raw_total_weight_g: float
    final_weight_g: float
    final_weight_measured: bool
    totals: dict[str, float | None]
    per_100g: dict[str, float | None]
    per_serving: dict[str, float | None] | None
    serving_weight_g: float | None
    servings: float | None
    ingredients: list[dict]
    is_estimated: bool
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def _r(x: float | None, nd: int = 2) -> float | None:
    return None if x is None else round(x, nd)


def calculate(ingredients: list[Ingredient], *, final_weight_g: float | None = None,
              yield_factor: float | None = None, servings: float | None = None,
              serving_weight_g: float | None = None, assume_estimated: bool = False) -> RecipeResult:
    if not ingredients:
        raise RecipeError("recipe has no ingredients")
    warnings: list[str] = []
    for ing in ingredients:
        if ing.weight_g is None or ing.weight_g <= 0:
            raise RecipeError(f"ingredient {ing.name!r}: weight must be > 0 g")
        if not (0 < ing.retention_factor <= 1):
            raise RecipeError(f"ingredient {ing.name!r}: retention_factor must be in (0, 1]")
        if ing.preparation_state and ing.preparation_state not in ("raw", "unknown", "not_applicable", "dried", "canned", "frozen"):
            warnings.append(f"{ing.name}: uses a '{ing.preparation_state}' food record — make sure weight_g is the "
                            f"weight in that state, not the raw weight")
        if ing.data_quality == "D":
            warnings.append(f"{ing.name}: ingredient data is unverified (quality D)")

    raw_total = sum(i.weight_g for i in ingredients)
    measured = final_weight_g is not None
    if final_weight_g is None:
        if yield_factor is None:
            raise RecipeError("final cooked weight is required (or give yield_factor = cooked/raw weight)")
        if yield_factor <= 0:
            raise RecipeError("yield_factor must be > 0")
        final_weight_g = raw_total * yield_factor
        warnings.append(f"final weight estimated from yield factor {yield_factor} — result is approximate")
    if final_weight_g <= 0:
        raise RecipeError("final cooked weight must be > 0")
    retained = sum(i.weight_g * i.retention_factor for i in ingredients)
    if final_weight_g > retained * 3:
        warnings.append("final weight is > 3× ingredient weight — check that water/broth is listed as an ingredient")
    if final_weight_g < retained * 0.25:
        warnings.append("final weight is < 25% of ingredient weight — check units (g vs kg)")

    totals: dict[str, float | None] = {}
    missing: dict[str, list[str]] = {}
    for k in NUTRIENT_KEYS:
        parts = [i.contribution(k) for i in ingredients]
        unknown = [i.name for i, p in zip(ingredients, parts) if p is None]
        if unknown:
            missing[k] = unknown
            totals[k] = None
        else:
            totals[k] = sum(parts)
    for k, names in missing.items():
        warnings.append(f"{k} unknown for: {', '.join(names)} — total for {k} not calculated")

    per100 = {k: (None if v is None else v / final_weight_g * 100) for k, v in totals.items()}

    if serving_weight_g is None and servings:
        serving_weight_g = final_weight_g / servings
    elif servings is None and serving_weight_g:
        servings = final_weight_g / serving_weight_g
    per_serving = None
    if serving_weight_g:
        per_serving = {k: (None if v is None else v * serving_weight_g / 100) for k, v in per100.items()}

    ing_out = [{
        "name": i.name, "food_id": i.food_id, "weight_g": i.weight_g, "retention_factor": i.retention_factor,
        **{k: _r(i.contribution(k)) for k in NUTRIENT_KEYS},
    } for i in ingredients]

    return RecipeResult(
        raw_total_weight_g=_r(raw_total, 1), final_weight_g=_r(final_weight_g, 1), final_weight_measured=measured,
        totals={k: _r(v) for k, v in totals.items()}, per_100g={k: _r(v) for k, v in per100.items()},
        per_serving=None if per_serving is None else {k: _r(v) for k, v in per_serving.items()},
        serving_weight_g=_r(serving_weight_g, 1), servings=_r(servings, 2), ingredients=ing_out,
        is_estimated=assume_estimated or not measured or bool(missing) or any(i.retention_factor < 1 for i in ingredients),
        warnings=warnings,
    )
