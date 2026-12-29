import json
import os

import pytest

from static_core.storage_crypto import EncryptedPayloadCodec, StorageCryptoError


class _TestKeyProvider:
    def __init__(self, key: bytes):
        self.key = key

    def load_or_create(self) -> bytes:
        return self.key


def test_encrypted_payload_round_trip_and_no_plaintext_leak():
    codec = EncryptedPayloadCodec(_TestKeyProvider(b"k" * 32))
    secret = b"private STATIC conversation text"
    envelope = codec.encrypt(secret, store="memory", schema_version=1, record_id="record-1")
    assert secret.decode() not in envelope
    assert codec.decrypt(envelope, store="memory", schema_version=1, record_id="record-1") == secret


def test_nonce_is_fresh_for_each_encryption():
    codec = EncryptedPayloadCodec(_TestKeyProvider(b"k" * 32))
    first = json.loads(codec.encrypt(b"same", store="tasks", schema_version=1, record_id="a"))
    second = json.loads(codec.encrypt(b"same", store="tasks", schema_version=1, record_id="a"))
    assert first["nonce"] != second["nonce"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"store": "conversations", "schema_version": 1, "record_id": "record-1"},
        {"store": "memory", "schema_version": 2, "record_id": "record-1"},
        {"store": "memory", "schema_version": 1, "record_id": "record-2"},
    ],
)
def test_ciphertext_is_bound_to_store_schema_and_record(kwargs):
    codec = EncryptedPayloadCodec(_TestKeyProvider(b"k" * 32))
    envelope = codec.encrypt(b"secret", store="memory", schema_version=1, record_id="record-1")
    with pytest.raises(StorageCryptoError):
        codec.decrypt(envelope, **kwargs)


def test_tampering_is_rejected():
    codec = EncryptedPayloadCodec(_TestKeyProvider(b"k" * 32))
    value = json.loads(
        codec.encrypt(b"secret", store="memory", schema_version=1, record_id="record-1")
    )
    value["ciphertext"] = value["ciphertext"][:-4] + "AAAA"
    with pytest.raises(StorageCryptoError):
        codec.decrypt(json.dumps(value), store="memory", schema_version=1, record_id="record-1")


def test_invalid_key_length_fails_closed():
    with pytest.raises(StorageCryptoError):
        EncryptedPayloadCodec(_TestKeyProvider(b"short"))


def test_dpapi_key_envelope_is_created_once_and_reopened_with_provider(tmp_path):
    from static_core.storage_crypto import WindowsDpapiKeyProvider

    provider = object.__new__(WindowsDpapiKeyProvider)
    provider.path = tmp_path / "key-envelope.json"
    provider._protect = lambda key: b"wrapped:" + key
    provider._unprotect = lambda value: value.removeprefix(b"wrapped:")
    first_key = provider.load_or_create()
    assert len(first_key) == 32
    assert provider.load_or_create() == first_key
    assert provider.path.exists()


def test_corrupt_dpapi_envelope_fails_closed(tmp_path):
    from static_core.storage_crypto import WindowsDpapiKeyProvider

    provider = object.__new__(WindowsDpapiKeyProvider)
    provider.path = tmp_path / "key-envelope.json"
    provider.path.write_text("not-json", encoding="utf-8")
    with pytest.raises(StorageCryptoError):
        provider.load_or_create()


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI integration test")
def test_windows_dpapi_protects_and_reopens_real_key(tmp_path):
    from static_core.storage_crypto import WindowsDpapiKeyProvider

    envelope_path = tmp_path / "static-key.json"
    first = WindowsDpapiKeyProvider(envelope_path).load_or_create()
    second = WindowsDpapiKeyProvider(envelope_path).load_or_create()

    assert len(first) == 32
    assert second == first
    assert first.hex() not in envelope_path.read_text(encoding="utf-8")
