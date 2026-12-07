"""Supabase Storage: keep AI-recognition photos (private bucket). Optional — skipped if not configured."""
from __future__ import annotations

import hashlib

from .config import settings


def upload_food_image(user_id: str, data: bytes, mime: str) -> str | None:
    if not (settings.supabase_url and settings.supabase_service_role_key):
        return None
    import httpx
    ext = {"image/png": "png", "image/webp": "webp", "image/heic": "heic"}.get(mime, "jpg")
    path = f"{user_id}/{hashlib.sha256(data).hexdigest()}.{ext}"
    r = httpx.post(f"{settings.supabase_url}/storage/v1/object/{settings.supabase_storage_bucket}/{path}",
                   content=data, timeout=30,
                   headers={"Authorization": f"Bearer {settings.supabase_service_role_key}",
                            "apikey": settings.supabase_service_role_key, "Content-Type": mime, "x-upsert": "true"})
    if r.status_code >= 300:
        return None  # photo storage is best-effort; analysis result is still returned
    return f"{settings.supabase_storage_bucket}/{path}"
