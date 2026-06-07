"""
SpectreC2 — AES-256-GCM encryption layer
Standalone module — no external dependencies
"""
import os
import base64
import hashlib
import hmac as hmac_mod

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    HAS_CRYPTOGRAPHY = True
except ImportError:
    HAS_CRYPTOGRAPHY = False

KEY_SIZE = 32
NONCE_SIZE = 12
TAG_SIZE = 16


class C2Crypto:
    def __init__(self, key: bytes = None):
        if key is None:
            key = os.urandom(KEY_SIZE)
        self.key = key

    @staticmethod
    def generate_key() -> bytes:
        return os.urandom(KEY_SIZE)

    def encrypt(self, plaintext: bytes, aad: bytes = b"") -> bytes:
        if HAS_CRYPTOGRAPHY:
            aesgcm = AESGCM(self.key)
            nonce = os.urandom(NONCE_SIZE)
            ct = aesgcm.encrypt(nonce, plaintext, aad)
            return nonce + ct
        else:
            return self._encrypt_fallback(plaintext)

    def decrypt(self, data: bytes, aad: bytes = b"") -> bytes:
        if HAS_CRYPTOGRAPHY:
            aesgcm = AESGCM(self.key)
            nonce = data[:NONCE_SIZE]
            ct = data[NONCE_SIZE:]
            return aesgcm.decrypt(nonce, ct, aad)
        else:
            return self._decrypt_fallback(data)

    def _encrypt_fallback(self, plaintext: bytes) -> bytes:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        aesgcm = AESGCM(self.key)
        nonce = os.urandom(NONCE_SIZE)
        ct = aesgcm.encrypt(nonce, plaintext, b"")
        return nonce + ct

    def _decrypt_fallback(self, data: bytes) -> bytes:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        aesgcm = AESGCM(self.key)
        nonce = data[:NONCE_SIZE]
        ct = data[NONCE_SIZE:]
        return aesgcm.decrypt(nonce, ct, b"")

    def serialize_key(self) -> str:
        return base64.b64encode(self.key).decode()

    @staticmethod
    def deserialize_key(b64: str) -> bytes:
        return base64.b64decode(b64)

    def encrypt_string(self, plaintext: str) -> str:
        return base64.b64encode(self.encrypt(plaintext.encode())).decode()

    def decrypt_string(self, b64_data: str) -> str:
        return self.decrypt(base64.b64decode(b64_data)).decode()

    def hmac_sign(self, data: bytes) -> bytes:
        return hmac_mod.new(self.key, data, hashlib.sha256).digest()

    def hmac_verify(self, data: bytes, sig: bytes) -> bool:
        return hmac_mod.compare_digest(self.hmac_sign(data), sig)


def derive_key(password: str, salt: bytes = None) -> tuple[bytes, bytes]:
    if salt is None:
        salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100000, dklen=32)
    return key, salt
