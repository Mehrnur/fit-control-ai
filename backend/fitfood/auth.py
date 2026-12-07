"""Supabase Auth for the FastAPI backend.

Asymmetric signing keys (ES256/RS256, Supabase default for new projects): the access token is
verified locally against https://<project>.supabase.co/auth/v1/.well-known/jwks.json (keys cached
≤10 min, as Supabase recommends), checking signature, exp and iss.
Legacy HS256 projects: the token is checked by calling GET /auth/v1/user (Supabase advises
against verifying HS256 locally with the shared secret).

The authenticated user id is the token's `sub` (auth.users.id).
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import jwt

from .config import settings


class AuthError(Exception):
    pass


@dataclass(frozen=True)
class AuthUser:
    id: str
    email: str | None
    role: str | None


_jwks_client: jwt.PyJWKClient | None = None
_jwks_created = 0.0


def _jwks() -> jwt.PyJWKClient:
    global _jwks_client, _jwks_created
    if _jwks_client is None or time.time() - _jwks_created > 600:
        _jwks_client = jwt.PyJWKClient(f"{settings.supabase_url}/auth/v1/.well-known/jwks.json", cache_keys=True, lifespan=600)
        _jwks_created = time.time()
    return _jwks_client


def _verify_remote(token: str) -> dict:
    import httpx
    if not settings.supabase_anon_key:
        raise AuthError("SUPABASE_ANON_KEY (publishable key) is required for HS256 projects")
    r = httpx.get(f"{settings.supabase_url}/auth/v1/user", timeout=10,
                  headers={"apikey": settings.supabase_anon_key, "Authorization": f"Bearer {token}"})
    if r.status_code != 200:
        raise AuthError("invalid or expired token")
    u = r.json()
    return {"sub": u["id"], "email": u.get("email"), "role": u.get("role")}


def verify_token(token: str) -> AuthUser:
    if not settings.supabase_url:
        raise AuthError("SUPABASE_URL is not configured")
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as e:
        raise AuthError(f"malformed token: {e}")
    alg = header.get("alg")
    if alg in ("ES256", "RS256"):
        try:
            key = _jwks().get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=[alg], issuer=f"{settings.supabase_url}/auth/v1",
                                options={"require": ["exp", "sub"], "verify_aud": False})
        except jwt.PyJWTError as e:
            raise AuthError(f"invalid token: {e}")
    elif alg == "HS256":
        claims = _verify_remote(token)
    else:
        raise AuthError(f"unsupported alg {alg}")
    if claims.get("role") not in (None, "authenticated"):
        raise AuthError("token role is not 'authenticated'")
    return AuthUser(claims["sub"], claims.get("email"), claims.get("role"))
