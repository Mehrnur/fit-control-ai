"""Settings read from environment / .env. Secrets never live in code."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
import re
import urllib.parse


def clean_db_url(raw: str) -> str:
    """Accept a pasted Supabase URI as-is: strips "[ ]" left around the password and
    percent-encodes special characters (, & % @ ...) in it."""
    m = re.match(r"^(postgres(?:ql)?://)([^:/@]+):(.*)@([^@]+)$", raw.strip())
    if not m:
        return raw.strip()
    scheme, user, pw, rest = m.groups()
    if pw.startswith("[") and pw.endswith("]"):
        pw = pw[1:-1]
    return f"{scheme}{user}:{urllib.parse.quote(urllib.parse.unquote(pw), safe='')}@{rest}"

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def _load_dotenv(path: Path = ROOT / ".env") -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


@dataclass(frozen=True)
class Settings:
    database_url: str = clean_db_url(os.getenv("DATABASE_URL", "postgresql://fit:fit@localhost:5432/fitfood"))
    usda_api_key: str | None = os.getenv("USDA_API_KEY") or None
    usda_api_base: str = os.getenv("USDA_API_BASE", "https://api.nal.usda.gov/fdc/v1")
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY") or None
    openai_vision_model: str = os.getenv("OPENAI_VISION_MODEL", "gpt-6.2-astra")
    # Household vessels (ml). Typical Uzbek piyola / kosa — adjust after local measurement.
    supabase_url: str | None = (os.getenv("SUPABASE_URL") or "").rstrip("/") or None
    supabase_anon_key: str | None = os.getenv("SUPABASE_ANON_KEY") or None
    supabase_service_role_key: str | None = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or None
    supabase_storage_bucket: str = os.getenv("SUPABASE_STORAGE_BUCKET", "food-images")
    # DEV ONLY: accept X-User-Id header instead of a Supabase token (never enable in production)
    auth_dev_header: bool = os.getenv("AUTH_DEV_HEADER", "false").lower() == "true"
    piyola_ml: float = float(os.getenv("PIYOLA_ML", "250"))
    kosa_ml: float = float(os.getenv("KOSA_ML", "500"))
    search_min_similarity: float = float(os.getenv("SEARCH_MIN_SIMILARITY", "0.3"))
    ai_match_min_score: float = float(os.getenv("AI_MATCH_MIN_SCORE", "0.55"))


settings = Settings()
US_CUP_ML = 236.588  # USDA "cup" = 8 US fl oz
