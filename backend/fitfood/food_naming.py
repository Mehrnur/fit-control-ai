"""UZ / RU / EN names and search aliases for source records (USDA descriptions are English only).

Names come from data/lexicon.json (reviewed language data). Untranslated English descriptors are
NOT copied into UZ/RU names (they stay in name_en); records that end up with the same UZ name are
grouped by the catalog step (duplicate_detector.build_catalog). Names are marked 'auto'
(machine-composed) until a person verifies them. Items with no lexicon match keep
name_uz/name_ru = NULL and status 'missing' — they still get English + translit aliases.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache

from .config import DATA_DIR
from .food_normalizer import normalize, split_usda_description

_PREP_WORDS = {
    "raw", "boiled", "cooked", "baked", "fried", "roasted", "grilled", "broiled", "steamed",
    "stewed", "braised", "poached", "scrambled", "microwaved", "dried", "canned", "frozen",
    "smoked", "prepared", "hard-boiled", "pan-fried", "deep-fried", "unprepared", "fresh",
}

_MODIFIERS = {
    "with skin": ("po‘sti bilan", "с кожурой"),
    "without skin": ("po‘stisiz", "без кожуры"),
    "flesh and skin": ("po‘sti bilan", "с кожурой"),
    "flesh": ("eti", "мякоть"),
    "whole": ("butun", "цельный"),
    "without salt": ("tuzsiz", "без соли"),
    "with salt": ("tuzli", "с солью"),
    "lean only": ("faqat yog‘siz qismi", "только постная часть"),
    "meat only": ("faqat go‘shti", "только мясо"),
    "meat and skin": ("go‘shti va terisi", "мясо и кожа"),
    "breast": ("to‘sh", "грудка"),
    "thigh": ("son", "бедро"),
    "drumstick": ("boldir", "голень"),
    "wing": ("qanot", "крыло"),
    "ground": ("qiyma", "фарш"),
    "nonfat": ("yog‘siz", "обезжиренный"),
    "lowfat": ("kam yog‘li", "нежирный"),
    "plain": ("tabiiy", "натуральный"),
    "sweetened": ("shirin", "подслащённый"),
    "unsweetened": ("shakarsiz", "без сахара"),
}


@dataclass
class NameResult:
    base_key: str | None
    name_uz: str | None
    name_ru: str | None
    name_en: str
    status: str                        # verified | auto | missing
    is_canonical: bool = False
    aliases: list[tuple[str, str, bool, float]] = field(default_factory=list)  # (alias, lang, is_primary, weight)


@lru_cache(maxsize=1)
def lexicon() -> dict:
    data = json.loads((DATA_DIR / "lexicon.json").read_text(encoding="utf-8"))
    # longest match first
    data["foods"].sort(key=lambda f: -len(f["match"]))
    return data


def _match_entry(description: str) -> dict | None:
    d = description.lower().strip()
    for f in lexicon()["foods"]:
        m = f["match"]
        # multi-segment keys ("nuts, pistachio") may be followed by more words: "nuts, pistachio nuts, raw"
        if d == m or d.startswith(m + ",") or d.startswith(m + " (") or ("," in m and d.startswith(m + " ")):
            return f
    return None


def _remainder(description: str, entry: dict) -> list[str]:
    consumed = len(split_usda_description(entry["match"]))
    parts = split_usda_description(description)[consumed:]
    return [p for p in parts if p.lower() not in _PREP_WORDS and not p.lower().startswith("cooked")]


def _translate_mods(parts: list[str]) -> tuple[list[str], list[str], list[str]]:
    uz, ru, rest = [], [], []
    for p in parts:
        t = _MODIFIERS.get(p.lower())
        if t:
            uz.append(t[0]); ru.append(t[1])
        else:
            rest.append(p)
    return uz, ru, rest


def name_usda_food(description: str, prep_state: str) -> NameResult:
    entry = _match_entry(description)
    english_short = description
    if entry is None:
        return _name_by_head(description, prep_state)

    prep = lexicon()["prep_states"].get(prep_state)
    canonical = bool(entry.get("canonical")) and description.lower().startswith(entry["canonical"].lower())
    rest_parts = [] if canonical else _remainder(description, entry)
    mod_uz, mod_ru, untranslated = _translate_mods(rest_parts)

    def compose(base: str, prep_word: str | None, mods: list[str]) -> str:
        s = base
        if prep_word:
            s += f", {prep_word}"
        if mods:
            s += ", " + ", ".join(mods)
        return s  # untranslated English details stay in name_en only

    name_uz = compose(entry["uz"], prep["uz"] if prep else None, mod_uz)
    name_ru = compose(entry["ru"], prep["ru"] if prep else None, mod_ru)

    # dropped English details → the UZ/RU name is incomplete: kept for search, hidden from the catalog
    res = NameResult(entry["key"], name_uz, name_ru, description, "missing" if untranslated else "auto",
                     is_canonical=canonical)
    # display names
    res.aliases += [(name_uz, "uz", True, 1.0), (name_ru, "ru", True, 1.0), (description, "en", True, 1.0)]
    # base names are what people actually type: "olma", "яблоко", "apple"
    w = 0.95 if canonical else 0.7
    res.aliases += [(entry["uz"], "uz", False, w), (entry["ru"], "ru", False, w), (entry["en"], "en", False, w)]
    for lang, syns in entry.get("synonyms", {}).items():
        for s in syns:
            res.aliases.append((s, lang, False, w * 0.9))
    return res


@lru_cache(maxsize=1)
def heads() -> dict:
    p = DATA_DIR / "lexicon_heads.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _name_by_head(description: str, prep_state: str) -> NameResult:
    """Fallback: translate only the first segment ("Fish", "Soup") and keep the rest in English."""
    parts = split_usda_description(description)
    head = heads().get(parts[0].lower()) if parts else None
    if head is None:
        res = NameResult(None, None, None, description, "missing")
        res.aliases.append((description, "en", True, 1.0))
        return res
    prep = lexicon()["prep_states"].get(prep_state)
    rest = [p for p in parts[1:] if p.lower() not in _PREP_WORDS and not p.lower().startswith("cooked")]
    mod_uz, mod_ru, untranslated = _translate_mods(rest)

    def compose(base, prep_word, mods):
        s = base + (f", {prep_word}" if prep_word else "") + ("".join(f", {m}" for m in mods))
        return s  # untranslated English details stay in name_en only

    name_uz = compose(head["uz"], prep["uz"] if prep else None, mod_uz)
    name_ru = compose(head["ru"], prep["ru"] if prep else None, mod_ru)
    res = NameResult(None, name_uz, name_ru, description, "missing" if untranslated else "auto")
    res.aliases += [(name_uz, "uz", True, 1.0), (name_ru, "ru", True, 1.0), (description, "en", True, 1.0),
                    (head["uz"], "uz", False, 0.6), (head["ru"], "ru", False, 0.6)]
    return res


def dedupe_aliases(aliases: list[tuple[str, str, bool, float]]) -> list[tuple[str, str, str, bool, float]]:
    """→ [(alias, lang, alias_norm, is_primary, weight)] unique per (lang, norm), best weight kept."""
    best: dict[tuple[str, str], tuple[str, str, str, bool, float]] = {}
    for alias, lang, primary, weight in aliases:
        n = normalize(alias)
        if not n:
            continue
        k = (lang, n)
        cur = best.get(k)
        if cur is None or weight > cur[4] or (primary and not cur[3]):
            best[k] = (alias, lang, n, primary or (cur[3] if cur else False), max(weight, cur[4] if cur else 0))
    return list(best.values())
