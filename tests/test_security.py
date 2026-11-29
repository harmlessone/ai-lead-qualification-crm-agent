import hashlib
import hmac

import pytest

from lead_agent.security import RateLimiter, hash_identifier, verify_signature


def test_signature_verification():
    body = b'{"ok":true}'
    digest = hmac.new(b"secret", body, hashlib.sha256).hexdigest()
    assert verify_signature(body, f"sha256={digest}", "secret")


@pytest.mark.parametrize("signature,secret", [(None, "secret"), ("bad", "secret"), ("sha256=bad", "")])
def test_signature_rejection(signature, secret):
    assert not verify_signature(b"body", signature, secret)


def test_identifier_hash_is_stable_and_private():
    result = hash_identifier(" Person@Example.com ", "key")
    assert result == hash_identifier("person@example.com", "key")
    assert "person" not in result


def test_rate_limiter_window():
    limiter = RateLimiter(2, 60)
    assert limiter.allow("client", 0)
    assert limiter.allow("client", 1)
    assert not limiter.allow("client", 2)
    assert limiter.allow("client", 60)


def test_invalid_rate_limiter():
    with pytest.raises(ValueError, match="positive"):
        RateLimiter(0)
