"""Password hashing shared by the seeder and the auth route (Argon2id)."""
from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# Argon2id with library defaults (RFC 9106 / OWASP guidance); the encoded hash
# carries its own parameters, so verification stays valid after tuning.
_hasher = PasswordHasher()


def hash_password(plain: str) -> str:
    return _hasher.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _hasher.verify(hashed, plain)
    except (VerifyMismatchError, ValueError):
        return False
    except Exception:  # noqa: BLE001 - malformed hash must not 500 the login
        return False


def needs_rehash(hashed: str) -> bool:
    try:
        return _hasher.check_needs_rehash(hashed)
    except Exception:  # noqa: BLE001
        return False
