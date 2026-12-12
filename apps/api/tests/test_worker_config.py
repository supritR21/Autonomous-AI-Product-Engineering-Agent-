from urllib.parse import parse_qs, urlsplit

from app.worker import broker_url


def test_upstash_tls_broker_requires_certificate_validation(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "rediss://:secret@redis.example:6379/0")
    parsed = urlsplit(broker_url())
    assert parsed.scheme == "rediss"
    assert parsed.hostname == "redis.example"
    assert parsed.password == "secret"
    assert parse_qs(parsed.query)["ssl_cert_reqs"] == ["required"]


def test_local_redis_url_is_unchanged(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/0")
    assert broker_url() == "redis://redis:6379/0"
