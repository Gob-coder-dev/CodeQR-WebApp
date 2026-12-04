from queue import Queue
from unittest.mock import Mock
from urllib.error import URLError

import analytics
from analytics import (
    AnalyticsConfig,
    build_headers,
    get_analytics_config,
    is_analytics_enabled,
)


def test_analytics_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("ANALYTICS_ENABLED", raising=False)

    assert is_analytics_enabled() is False
    assert get_analytics_config() is None


def test_analytics_config_uses_secret_key(monkeypatch):
    monkeypatch.setenv("ANALYTICS_ENABLED", "true")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co/")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_demo")

    assert get_analytics_config() == AnalyticsConfig(
        endpoint="https://example.supabase.co/rest/v1/analytics_events",
        api_key="sb_secret_demo",
    )


def test_secret_key_headers_do_not_use_authorization_header():
    headers = build_headers("sb_secret_demo")

    assert headers["apikey"] == "sb_secret_demo"
    assert "Authorization" not in headers


def test_legacy_service_role_headers_use_authorization_header():
    headers = build_headers("legacy-service-role-key")

    assert headers["apikey"] == "legacy-service-role-key"
    assert headers["Authorization"] == "Bearer legacy-service-role-key"


def test_analytics_reuses_worker_and_drops_events_when_queue_is_full(monkeypatch):
    pending = Queue(maxsize=1)
    config = AnalyticsConfig("https://example.supabase.co/rest/v1/analytics_events", "sb_secret_demo")
    worker = Mock()
    create_worker = Mock(return_value=worker)
    monkeypatch.setattr(analytics, "worker", None)
    monkeypatch.setattr(analytics, "event_queue", pending)
    monkeypatch.setattr(analytics, "get_analytics_config", lambda: config)
    monkeypatch.setattr(analytics.threading, "Thread", create_worker)

    analytics.track_event("server_visit")
    analytics.track_event("qr_generated")

    create_worker.assert_called_once()
    worker.start.assert_called_once()
    assert pending.get_nowait() == (config, "server_visit")


def test_analytics_logs_network_error_without_secrets(monkeypatch, caplog):
    config = AnalyticsConfig("https://example.supabase.co/rest/v1/analytics_events", "sb_secret_demo")

    def reject_delivery(request, timeout):
        assert request.data == b'{"event_name": "qr_generated"}'
        assert timeout == 2
        raise URLError("private request details")

    monkeypatch.setattr(analytics.urlrequest, "urlopen", reject_delivery)
    analytics.send_analytics_event(config, "qr_generated")

    assert "Analytics delivery failed (URLError)" in caplog.text
    assert config.api_key not in caplog.text
    assert "private request details" not in caplog.text
