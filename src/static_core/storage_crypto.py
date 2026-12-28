"""Authenticated local payload encryption and Windows DPAPI key protection.

This module is deliberately a storage primitive, not a migration mechanism.
Stores must opt into it explicitly and must fail closed when key access fails.
"""

from __future__ import annotations

import base64
import ctypes
import json
import os
import secrets
from pathlib import Path
from typing import Protocol

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_FORMAT_VERSION = 1
_KEY_BYTES = 32
_NONCE_BYTES = 12
_ENTROPY = b"STATIC local data encryption key v1"


class StorageCryptoError(RuntimeError):
    """Encrypted storage could not be accessed or authenticated."""


class KeyProvider(Protocol):
    def load_or_create(self) -> bytes:
        """Return the installation's 256-bit data-encryption key."""


class WindowsDpapiKeyProvider:
    """Protect a random per-install key with the current Windows user's DPAPI."""

    def __init__(self, envelope_path: str | Path) -> None:
        if os.name != "nt":
            raise StorageCryptoError("Windows DPAPI is available only on Windows.")
        self.path = Path(envelope_path).expanduser()

    def load_or_create(self) -> bytes:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            return self._read_existing()
        key = secrets.token_bytes(_KEY_BYTES)
        protected = self._protect(key)
        envelope = json.dumps(
            {
                "version": _FORMAT_VERSION,
                "protected_key": base64.b64encode(protected).decode("ascii"),
            },
            separators=(",", ":"),
        ).encode("utf-8")
        try:
            with self.path.open("xb") as stream:
                stream.write(envelope)
                stream.flush()
                os.fsync(stream.fileno())
        except FileExistsError:
            return self._read_existing()
        except OSError as exc:
            raise StorageCryptoError("The protected storage key could not be saved.") from exc
        return key

    def _read_existing(self) -> bytes:
        try:
            envelope = json.loads(self.path.read_text(encoding="utf-8"))
            if envelope.get("version") != _FORMAT_VERSION:
                raise StorageCryptoError("The protected storage key format is unsupported.")
            protected = base64.b64decode(envelope["protected_key"], validate=True)
            key = self._unprotect(protected)
        except StorageCryptoError:
            raise
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise StorageCryptoError(
                "The protected storage key is unavailable or invalid."
            ) from exc
        if len(key) != _KEY_BYTES:
            raise StorageCryptoError("The protected storage key has an invalid length.")
        return key

    @staticmethod
    def _dpapi(data: bytes, *, protect: bool) -> bytes:
        if os.name != "nt":
            raise StorageCryptoError("Windows DPAPI is available only on Windows.")

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", ctypes.c_ulong), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

        def blob(value: bytes) -> tuple[DATA_BLOB, ctypes.Array]:
            buffer = ctypes.create_string_buffer(value, len(value))
            pointer = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte))
            return DATA_BLOB(len(value), pointer), buffer

        source, source_buffer = blob(data)
        entropy, entropy_buffer = blob(_ENTROPY)
        output = DATA_BLOB()
        crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        crypt32.CryptProtectData.argtypes = [
            ctypes.POINTER(DATA_BLOB),
            ctypes.c_wchar_p,
            ctypes.POINTER(DATA_BLOB),
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.POINTER(DATA_BLOB),
        ]
        crypt32.CryptProtectData.restype = ctypes.c_int
        crypt32.CryptUnprotectData.argtypes = [
            ctypes.POINTER(DATA_BLOB),
            ctypes.POINTER(ctypes.c_wchar_p),
            ctypes.POINTER(DATA_BLOB),
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.POINTER(DATA_BLOB),
        ]
        crypt32.CryptUnprotectData.restype = ctypes.c_int
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        if protect:
            ok = crypt32.CryptProtectData(
                ctypes.byref(source),
                "STATIC data key",
                ctypes.byref(entropy),
                None,
                None,
                0x1,
                ctypes.byref(output),
            )
        else:
            ok = crypt32.CryptUnprotectData(
                ctypes.byref(source),
                None,
                ctypes.byref(entropy),
                None,
                None,
                0x1,
                ctypes.byref(output),
            )
        _ = source_buffer, entropy_buffer
        if not ok:
            raise StorageCryptoError("Windows could not unlock the local storage key.")
        try:
            return ctypes.string_at(output.pbData, output.cbData)
        finally:
            kernel32.LocalFree(output.pbData)

    def _protect(self, key: bytes) -> bytes:
        return self._dpapi(key, protect=True)

    def _unprotect(self, value: bytes) -> bytes:
        return self._dpapi(value, protect=False)


class EncryptedPayloadCodec:
    """AES-256-GCM codec with store/schema/record-bound associated data."""

    def __init__(self, key_provider: KeyProvider) -> None:
        key = key_provider.load_or_create()
        if len(key) != _KEY_BYTES:
            raise StorageCryptoError("The storage key must contain exactly 256 bits.")
        self._cipher = AESGCM(key)

    @staticmethod
    def _aad(store: str, schema_version: int, record_id: str) -> bytes:
        if not store or not record_id or schema_version < 1:
            raise ValueError("Store, schema version, and record identity are required.")
        return f"STATIC|{store}|{schema_version}|{record_id}".encode()

    def encrypt(self, plaintext: bytes, *, store: str, schema_version: int, record_id: str) -> str:
        nonce = secrets.token_bytes(_NONCE_BYTES)
        ciphertext = self._cipher.encrypt(
            nonce, plaintext, self._aad(store, schema_version, record_id)
        )
        return json.dumps(
            {
                "version": _FORMAT_VERSION,
                "nonce": base64.b64encode(nonce).decode("ascii"),
                "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
            },
            separators=(",", ":"),
        )

    def decrypt(self, envelope: str, *, store: str, schema_version: int, record_id: str) -> bytes:
        try:
            value = json.loads(envelope)
            if value.get("version") != _FORMAT_VERSION:
                raise StorageCryptoError("Encrypted payload format is unsupported.")
            nonce = base64.b64decode(value["nonce"], validate=True)
            ciphertext = base64.b64decode(value["ciphertext"], validate=True)
            if len(nonce) != _NONCE_BYTES:
                raise StorageCryptoError("Encrypted payload nonce is invalid.")
            return self._cipher.decrypt(
                nonce, ciphertext, self._aad(store, schema_version, record_id)
            )
        except StorageCryptoError:
            raise
        except (InvalidTag, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise StorageCryptoError("Encrypted payload failed authentication.") from exc
