"""Fernet symmetric encryption for sensitive tokens and provider API keys."""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


class SecretCipher:
    """Encrypts and decrypts secrets at rest using Fernet."""

    def __init__(self, key: str | None = None) -> None:
        settings = get_settings()
        raw_key = key or settings.encryption_key
        if raw_key and len(raw_key) == 44:
            try:
                self._fernet = Fernet(raw_key.encode("utf-8"))
                return
            except Exception:
                pass
        # Derive a deterministic 32-byte Fernet key from jwt_secret_key for dev fallback
        digest = hashlib.sha256((raw_key or settings.jwt_secret_key).encode("utf-8")).digest()
        derived_key = base64.urlsafe_b64encode(digest)
        self._fernet = Fernet(derived_key)

    def encrypt(self, plaintext: str | None) -> str | None:
        if not plaintext:
            return None
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: str | None) -> str | None:
        if not ciphertext:
            return None
        try:
            return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
        except InvalidToken:
            return None


def mask_secret(value: str | None) -> str:
    """Return masked preview without exposing secret material."""
    if not value:
        return ""
    if len(value) <= 8:
        return "****"
    return f"{value[:4]}...{value[-4:]}"
