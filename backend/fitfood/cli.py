"""python -m fitfood.cli <command>

  migrate            apply db/migrations + seed sources, categories, nutrient definitions
  recipes            (re)calculate and load Uzbek system recipes (needs USDA SR Legacy imported)
  duplicates         detect cross-source duplicates and mark duplicate_of_id
  offline-pack PATH  export the mobile offline SQLite pack
  stats              counts per source / category / quality
"""
import json
import sys
from pathlib import Path

from . import duplicate_detector, seed
from .db import connect, migrate
from .food_search import export_offline_pack
from .recipe_engine import load_system_recipes


def main(argv=None):
    argv = argv or sys.argv[1:]
    if not argv:
        print(__doc__); return 1
    cmd, conn = argv[0], connect()
    try:
        if cmd == "migrate":
            print("applied:", migrate(conn))
            with conn.transaction():
                seed.seed_reference(conn)
        elif cmd == "recipes":
            out = load_system_recipes(conn); conn.commit()
            print(json.dumps(out, ensure_ascii=False, indent=1))
            return 1 if out["failed"] else 0
        elif cmd == "duplicates":
            with conn.transaction():
                pairs = duplicate_detector.run(conn)
            print(f"{len(pairs)} duplicates marked")
        elif cmd == "offline-pack":
            print(export_offline_pack(conn, Path(argv[1])), "foods exported")
        elif cmd == "stats":
            for q in ("SELECT s.code, count(f.id) FROM food_sources s LEFT JOIN food_items f ON f.source_id=s.id GROUP BY 1 ORDER BY 2 DESC",
                      "SELECT c.code, count(f.id) FROM food_categories c LEFT JOIN food_items f ON f.category_id=c.id GROUP BY 1 ORDER BY 2 DESC",
                      "SELECT data_quality::text, count(*) FROM food_items GROUP BY 1 ORDER BY 1",
                      "SELECT name_translation::text, count(*) FROM food_items GROUP BY 1"):
                print("\n".join(f"  {tuple(r.values())}" for r in conn.execute(q))); print()
        else:
            print(__doc__); return 1
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
