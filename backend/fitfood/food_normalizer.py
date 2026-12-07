"""Text normalisation, transliteration, preparation-state and category detection.

The search key ("norm") of any string is: NFKC → lower-case → Cyrillic (Russian and
Uzbek) transliterated to Uzbek-style Latin → apostrophes (o‘ g‘ ʼ) removed → anything
that is not a letter/digit becomes a space. So "Pomidor", "помидор" and "ПОМИДОР"
all normalise to "pomidor"; "Go‘sht", "go'sht", "гўшт" all become "gosht".
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# Russian + Uzbek Cyrillic → Uzbek Latin (official 1995 alphabet, simplified).
_CYR = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "j",
    "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "x", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "", "ы": "i", "ь": "", "э": "e", "ю": "yu",
    "я": "ya",
    # Uzbek-specific
    "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h",
}
_APOSTROPHES = "'`ʻʼ‘’´ˈ"
_NON_ALNUM = re.compile(r"[^0-9a-z]+")


def transliterate(text: str) -> str:
    """Cyrillic → Latin. Latin text passes through unchanged."""
    out = []
    for ch in text:
        low = ch.lower()
        if low in _CYR:
            t = _CYR[low]
            out.append(t.capitalize() if ch.isupper() and t else t)
        else:
            out.append(ch)
    return "".join(out)


def normalize(text: str | None) -> str:
    if not text:
        return ""
    s = unicodedata.normalize("NFKC", text).lower()
    s = transliterate(s)
    for a in _APOSTROPHES:
        s = s.replace(a, "")
    # strip remaining diacritics (é → e)
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    s = _NON_ALNUM.sub(" ", s)
    return " ".join(s.split())


def normalize_brand(text: str | None) -> str:
    return normalize(text)


# ------------------------------------------------------------------ preparation state
# Ordered: the first matching rule wins, so more specific phrases come first.
_PREP_RULES: list[tuple[str, str]] = [
    (r"\bdeep[- ]fried\b", "deep_fried"),
    (r"\b(pan[- ]?fried|fried|sauteed|sautéed)\b", "fried"),
    (r"\b(hard[- ]boiled|soft[- ]boiled|boiled|cooked, boiled|simmered)\b", "boiled"),
    (r"\bpoached\b", "poached"),
    (r"\bscrambled\b", "scrambled"),
    (r"\bsteamed\b", "steamed"),
    (r"\bgrilled\b", "grilled"),
    (r"\bbroiled\b", "broiled"),
    (r"\b(baked|cooked, baked)\b", "baked"),
    (r"\broasted\b", "roasted"),
    (r"\bbraised\b", "braised"),
    (r"\bstewed\b", "stewed"),
    (r"\bmicrowaved\b", "microwaved"),
    (r"\bsmoked\b", "smoked"),
    (r"\b(dried|dehydrated|dry)\b", "dried"),
    (r"\bcanned\b", "canned"),
    (r"\bfrozen\b", "frozen"),
    (r"\bcooked\b", "cooked"),
    (r"\b(prepared|ready-to-eat|ready to eat)\b", "prepared"),
    (r"\braw\b", "raw"),
]
_PREP_COMPILED = [(re.compile(p, re.I), s) for p, s in _PREP_RULES]

# "raw" wins over "frozen"/"dried" only when the item is explicitly raw and not processed
_RAW = re.compile(r"\braw\b", re.I)
_UNPREPARED = re.compile(r"\bunprepared\b", re.I)


def detect_preparation_state(description: str) -> str:
    d = description or ""
    if _UNPREPARED.search(d):
        # e.g. "Rice, white, long-grain, regular, raw" vs "... dry, unprepared" mixes
        return "raw"
    for rx, state in _PREP_COMPILED:
        if rx.search(d):
            # "Fish, salmon, raw, frozen" → raw is more informative than frozen
            if state in {"frozen", "dried", "canned", "smoked"} and _RAW.search(d) and state == "frozen":
                return "raw"
            return state
    return "unknown"


# ------------------------------------------------------------------ category mapping
@dataclass(frozen=True)
class CategoryRule:
    category: str
    usda_categories: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()


# USDA food_category.description (SR Legacy / Foundation) → our category, refined by keywords.
_USDA_CATEGORY_MAP = {
    "dairy and egg products": "dairy",
    "spices and herbs": "spices",
    "baby foods": "packaged_products",
    "fats and oils": "oils",
    "poultry products": "poultry",
    "soups, sauces, and gravies": "international_foods",
    "sausages and luncheon meats": "meat",
    "breakfast cereals": "grains",
    "fruits and fruit juices": "fruits",
    "pork products": "meat",
    "vegetables and vegetable products": "vegetables",
    "nut and seed products": "nuts",
    "beef products": "meat",
    "beverages": "drinks",
    "alcoholic beverages": "drinks",
    "finfish and shellfish products": "fish",
    "legumes and legume products": "legumes",
    "lamb, veal, and game products": "meat",
    "baked products": "bread",
    "sweets": "sweets",
    "cereal grains and pasta": "grains",
    "fast foods": "fast_food",
    "meals, entrees, and side dishes": "international_foods",
    "snacks": "packaged_products",
    "american indian/alaska native foods": "international_foods",
    "restaurant foods": "international_foods",
}

_SHELLFISH = re.compile(
    r"\b(shrimp|prawn|crab|lobster|crayfish|crustaceans|mollusks|clam|mussel|oyster|scallop|squid|octopus|cuttlefish|abalone|whelk|snail)s?\b",
    re.I,
)
_EGG = re.compile(r"^(egg|eggs)\b", re.I)
_JUICE = re.compile(r"\bjuice\b", re.I)
_SWEET_BAKED = re.compile(r"\b(cake|cookie|cookies|pie|pastry|pastries|doughnut|danish|brownie|muffin|cheesecake|croissant|wafer)s?\b", re.I)


# FNDDS uses WWEIA categories: ordered keyword rules on the WWEIA description (first match wins)
_WWEIA_RULES: list[tuple[str, str]] = [
    (r"^baby|formula|human milk", "packaged_products"),
    (r"pizza|burger|frankfurter sandwich|chicken fillet sandwich|nachos|burritos|french fries|chicken patties|sandwich", "fast_food"),
    (r"mixed dishes|macaroni and cheese|fried rice|stir-fry|egg rolls|mexican|soups|vegetable dishes|turnovers|bean, pea, legume dishes", "international_foods"),
    (r"juice|soft drinks|water|coffee|^tea|beer|wine|liquor|drinks|beverages|smoothies|milk shakes|plant-based milk", "drinks"),
    (r"^milk|flavored milk|cheese|yogurt|cream", "dairy"),
    (r"^eggs", "eggs"),
    (r"shellfish", "seafood"),
    (r"^fish", "fish"),
    (r"chicken|turkey|poultry", "poultry"),
    (r"beef|pork|lamb|liver|cold cuts|bacon|frankfurters|sausages", "meat"),
    (r"beans, peas|soy and meat-alternative", "legumes"),
    (r"nuts and seeds", "nuts"),
    (r"yeast breads|rolls and buns|bagels|tortillas$", "bread"),
    (r"cakes|cookies|doughnuts|candy|ice cream|pudding|gelatins|sugars and honey|jams|cereal bars|nutrition bars|biscuits, muffins|pancakes", "sweets"),
    (r"rice|pasta|cereal|oatmeal|grits", "grains"),
    (r"chips|popcorn|pretzels|crackers", "packaged_products"),
    (r"butter and animal fats|margarine|vegetable oils|mayonnaise", "oils"),
    (r"condiments|sauces|dips|pickles|sugar substitutes|protein and nutritional powders", "packaged_products"),
    (r"apples|bananas|grapes|peaches|strawberries|berries|citrus fruits|melons|dried fruits|fruits|pears|pineapple|mango", "fruits"),
    (r"tomatoes|carrots|vegetables|broccoli|spinach|lettuce|string beans|cabbage|onions|corn|potato|coleslaw", "vegetables"),
]
_WWEIA_COMPILED = [(re.compile(p, re.I), c) for p, c in _WWEIA_RULES]


def map_wweia_category(wweia: str | None, description: str) -> str:
    w = (wweia or "").strip()
    for rx, cat in _WWEIA_COMPILED:
        if rx.search(w):
            if cat == "fish" and _SHELLFISH.search(description or ""):
                return "seafood"
            return cat
    return "international_foods"


def map_usda_category(usda_category: str | None, description: str) -> str:
    """Return our category code for a USDA SR Legacy / Foundation food."""
    cat = _USDA_CATEGORY_MAP.get((usda_category or "").strip().lower())
    desc = description or ""
    if cat == "dairy" and _EGG.search(desc):
        return "eggs"
    if cat == "fish" and _SHELLFISH.search(desc):
        return "seafood"
    if cat == "fruits" and _JUICE.search(desc):
        return "drinks"
    if cat == "bread" and _SWEET_BAKED.search(desc):
        return "sweets"
    if cat is None:
        return "international_foods"
    return cat


def map_branded_category(branded_category: str | None) -> str:
    """Branded foods are packaged products, except clear drink/sweet/fast-food cases."""
    c = (branded_category or "").lower()
    if any(k in c for k in ("soda", "water", "juice", "drink", "beverage", "coffee", "tea")):
        return "drinks"
    if any(k in c for k in ("candy", "chocolate", "confection", "ice cream", "cookies", "biscuits", "cakes")):
        return "sweets"
    return "packaged_products"


def split_usda_description(description: str) -> list[str]:
    return [p.strip() for p in (description or "").split(",") if p.strip()]
