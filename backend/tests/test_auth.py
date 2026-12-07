import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from fitfood import auth


class _FakeJWKS:
    def __init__(self, pub):
        self.pub = pub

    def get_signing_key_from_jwt(self, token):
        return type("K", (), {"key": self.pub})()


@pytest.fixture
def es256(monkeypatch):
    priv = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(auth.settings.__class__, "supabase_url", "https://proj.supabase.co", raising=False)
    object.__setattr__(auth.settings, "supabase_url", "https://proj.supabase.co")
    monkeypatch.setattr(auth, "_jwks", lambda: _FakeJWKS(priv.public_key()))
    yield priv
    object.__setattr__(auth.settings, "supabase_url", None)


def _tok(priv, **kw):
    claims = {"sub": "11111111-1111-1111-1111-111111111111", "role": "authenticated",
              "iss": "https://proj.supabase.co/auth/v1", "exp": int(time.time()) + 600, **kw}
    return jwt.encode(claims, priv, algorithm="ES256", headers={"kid": "k1"})


def test_valid_supabase_token(es256):
    u = auth.verify_token(_tok(es256, email="a@b.c"))
    assert u.id == "11111111-1111-1111-1111-111111111111" and u.role == "authenticated"


def test_expired_and_wrong_issuer_rejected(es256):
    with pytest.raises(auth.AuthError):
        auth.verify_token(_tok(es256, exp=int(time.time()) - 10))
    with pytest.raises(auth.AuthError):
        auth.verify_token(_tok(es256, iss="https://evil.example/auth/v1"))


def test_wrong_key_rejected(es256):
    other = ec.generate_private_key(ec.SECP256R1())
    with pytest.raises(auth.AuthError):
        auth.verify_token(_tok(other))


def test_anon_role_rejected(es256):
    with pytest.raises(auth.AuthError):
        auth.verify_token(_tok(es256, role="anon"))
