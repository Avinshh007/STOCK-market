"""
Unit tests for security, token encryption, and masking utilities.
"""

from backend.app.core.security import encrypt_token, decrypt_token, mask_token


def test_encrypt_decrypt_roundtrip():
    """Verify that plaintext tokens encrypt and decrypt losslessly."""
    raw_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.testpayload.signature12345"
    encrypted = encrypt_token(raw_token)

    assert encrypted != raw_token
    assert len(encrypted) > len(raw_token)

    decrypted = decrypt_token(encrypted)
    assert decrypted == raw_token


def test_token_masking():
    """Verify that tokens are safely masked and never exposed in plaintext."""
    token = "abcdefghijklmnopqrstuvwxyz123456"
    masked = mask_token(token)

    assert masked == "abcdef...3456"
    assert "ghijklm" not in masked

    # None or short cases
    assert mask_token(None) == "None"
    assert mask_token("short") == "********"
