"""The lock (README, "Lock"): AES-256-GCM, with a key derived from the password by PBKDF2-HMAC-SHA256.

The page decrypts with the Web Crypto API, which does the same: the ciphertext is AES-GCM's output, the tag
appended, and the password is normalised to NFC and encoded in UTF-8 on both sides.
"""

from __future__ import annotations

import base64
import hashlib
import os
import unicodedata

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ITERATIONS = 600_000
MIN_PASSWORD_LENGTH = 12


class WrongPassword(Exception):
    """The password doesn't open the chest."""


def _key(password: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", unicodedata.normalize("NFC", password).encode("utf-8"), salt, iterations, 32)


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def encrypt(data: bytes, password: str) -> tuple[dict, bytes]:
    """The lock's parameters, for the page to derive the key, and the ciphertext."""
    salt, nonce = os.urandom(16), os.urandom(12)
    ciphertext = AESGCM(_key(password, salt, ITERATIONS)).encrypt(nonce, data, None)
    return {"cipher": "AES-256-GCM", "kdf": "PBKDF2-HMAC-SHA256", "iterations": ITERATIONS,
            "salt": _b64(salt), "nonce": _b64(nonce)}, ciphertext


def decrypt(lock: dict, ciphertext: bytes, password: str) -> bytes:
    key = _key(password, base64.b64decode(lock["salt"]), int(lock["iterations"]))
    try:
        return AESGCM(key).decrypt(base64.b64decode(lock["nonce"]), ciphertext, None)
    except InvalidTag:
        raise WrongPassword("wrong password") from None
