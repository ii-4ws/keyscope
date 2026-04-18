import pytest

from keyscope.crypto import decrypt, derive_key, encrypt, generate_salt


class TestKeyDerivation:
    def test_derive_key_deterministic(self) -> None:
        salt = b"0123456789abcdef"
        k1 = derive_key("password", salt)
        k2 = derive_key("password", salt)
        assert k1 == k2
        assert len(k1) == 32

    def test_different_salt_different_key(self) -> None:
        k1 = derive_key("password", b"salt_one________")
        k2 = derive_key("password", b"salt_two________")
        assert k1 != k2

    def test_different_passphrase_different_key(self) -> None:
        salt = b"0123456789abcdef"
        k1 = derive_key("alpha", salt)
        k2 = derive_key("bravo", salt)
        assert k1 != k2


class TestEncryptDecrypt:
    def test_round_trip(self) -> None:
        key = derive_key("secret", generate_salt())
        plaintext = b"hello world"
        blob = encrypt(plaintext, key)
        assert decrypt(blob, key) == plaintext

    def test_wrong_key_fails(self) -> None:
        from cryptography.exceptions import InvalidTag

        salt = generate_salt()
        key1 = derive_key("right", salt)
        key2 = derive_key("wrong", salt)
        blob = encrypt(b"sensitive data", key1)
        with pytest.raises(InvalidTag):
            decrypt(blob, key2)

    def test_tampered_ciphertext_fails(self) -> None:
        from cryptography.exceptions import InvalidTag

        key = derive_key("key", generate_salt())
        blob = bytearray(encrypt(b"data", key))
        blob[-1] ^= 0xFF
        with pytest.raises(InvalidTag):
            decrypt(bytes(blob), key)

    def test_empty_plaintext(self) -> None:
        key = derive_key("key", generate_salt())
        blob = encrypt(b"", key)
        assert decrypt(blob, key) == b""

    def test_large_plaintext(self) -> None:
        key = derive_key("key", generate_salt())
        data = b"A" * 100_000
        blob = encrypt(data, key)
        assert decrypt(blob, key) == data

    def test_ciphertext_longer_than_plaintext(self) -> None:
        key = derive_key("key", generate_salt())
        plaintext = b"short"
        blob = encrypt(plaintext, key)
        assert len(blob) > len(plaintext)
