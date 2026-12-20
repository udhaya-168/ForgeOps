"""Encryption for sensitive configuration values (AI provider API keys).

The Fernet key is derived from a platform secret with SHA-256, so no extra
key file is stored next to the database. Rotating the secret makes existing
ciphertexts undecryptable: stored API keys must be re-entered (or re-encrypted
with a dedicated maintenance script) after rotation.
"""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken


class SecretDecryptionError(Exception):
    """Raised when stored ciphertext cannot be decrypted with the active key."""


class SecretCipher:
    """Encrypt and decrypt small secrets with Fernet (AES + HMAC)."""

    def __init__(self, secret: str) -> None:
        if not secret:
            raise ValueError("secret must not be empty")
        digest = hashlib.sha256(secret.encode("utf-8")).digest()
        self._fernet = Fernet(base64.urlsafe_b64encode(digest))

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError) as exc:
            raise SecretDecryptionError(
                "stored secret cannot be decrypted with the active key"
            ) from exc
