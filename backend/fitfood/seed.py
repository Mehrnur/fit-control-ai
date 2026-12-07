"""Reference data: sources, categories, nutrient definitions. Idempotent."""
from __future__ import annotations

import json

from .config import DATA_DIR
from .nutrient_mapper import NUTRIENTS


def seed_reference(conn) -> None:
    for s in json.loads((DATA_DIR / "sources.json").read_text(encoding="utf-8")):
        conn.execute(
            """INSERT INTO food_sources (code, name, publisher, url, version, license, attribution,
                                         default_quality, is_official, notes)
               VALUES (%(code)s, %(name)s, %(publisher)s, %(url)s, %(version)s, %(license)s,
                       %(attribution)s, %(default_quality)s, %(is_official)s, %(notes)s)
               ON CONFLICT (code) DO UPDATE SET name=EXCLUDED.name, publisher=EXCLUDED.publisher,
                 url=EXCLUDED.url, version=COALESCE(EXCLUDED.version, food_sources.version),
                 license=EXCLUDED.license, attribution=EXCLUDED.attribution,
                 default_quality=EXCLUDED.default_quality, is_official=EXCLUDED.is_official,
                 notes=EXCLUDED.notes""",
            {"version": None, "attribution": None, "notes": None, "url": None, "publisher": None, **s},
        )
    for c in json.loads((DATA_DIR / "categories.json").read_text(encoding="utf-8")):
        conn.execute(
            """INSERT INTO food_categories (code, name_uz, name_ru, name_en, sort_order)
               VALUES (%(code)s, %(name_uz)s, %(name_ru)s, %(name_en)s, %(sort_order)s)
               ON CONFLICT (code) DO UPDATE SET name_uz=EXCLUDED.name_uz, name_ru=EXCLUDED.name_ru,
                 name_en=EXCLUDED.name_en, sort_order=EXCLUDED.sort_order""",
            c,
        )
    for n in NUTRIENTS:
        conn.execute(
            """INSERT INTO nutrient_definitions (code, name_uz, name_ru, name_en, unit, usda_nutrient_ids, sort_order)
               VALUES (%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (code) DO UPDATE SET name_uz=EXCLUDED.name_uz, name_ru=EXCLUDED.name_ru,
                 name_en=EXCLUDED.name_en, unit=EXCLUDED.unit, usda_nutrient_ids=EXCLUDED.usda_nutrient_ids,
                 sort_order=EXCLUDED.sort_order""",
            (n.code, n.name_uz, n.name_ru, n.name_en, n.unit, list(n.usda_ids), n.sort_order),
        )


def ids(conn) -> dict:
    """Lookup maps used by importers."""
    return {
        "source": {r["code"]: r["id"] for r in conn.execute("SELECT code, id FROM food_sources")},
        "source_quality": {r["code"]: r["default_quality"] for r in conn.execute("SELECT code, default_quality::text FROM food_sources")},
        "category": {r["code"]: r["id"] for r in conn.execute("SELECT code, id FROM food_categories")},
        "nutrient": {r["code"]: r["id"] for r in conn.execute("SELECT code, id FROM nutrient_definitions")},
    }
