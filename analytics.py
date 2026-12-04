from __future__ import annotations

import json
import logging
import os
import threading
from dataclasses import dataclass
from queue import Full, Queue
from urllib import request as urlrequest
from urllib.error import HTTPError, URLError

VALID_EVENTS = {"server_visit", "qr_generated"}
TRUTHY_VALUES = {"1", "true", "yes", "on"}
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AnalyticsConfig:
    endpoint: str
    api_key: str


event_queue: Queue[tuple[AnalyticsConfig, str]] = Queue(maxsize=128)
worker_lock = threading.Lock()
worker: threading.Thread | None = None


def is_analytics_enabled() -> bool:
    return os.environ.get("ANALYTICS_ENABLED", "").strip().lower() in TRUTHY_VALUES


def get_analytics_config() -> AnalyticsConfig | None:
    if not is_analytics_enabled():
        return None

    supabase_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    api_key = (
        os.environ.get("SUPABASE_SECRET_KEY", "").strip()
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    )
    if not supabase_url or not api_key:
        return None

    return AnalyticsConfig(
        endpoint=f"{supabase_url}/rest/v1/analytics_events",
        api_key=api_key,
    )


def build_headers(api_key: str) -> dict[str, str]:
    headers = {
        "apikey": api_key,
        "Content-Type": "application/json",
        "Prefer": "return=minimal",
        "User-Agent": "qr-code-converter-server",
    }

    if not api_key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {api_key}"

    return headers


def send_analytics_event(config: AnalyticsConfig, event_name: str) -> None:
    payload = json.dumps({"event_name": event_name}).encode("utf-8")
    try:
        request = urlrequest.Request(
            config.endpoint,
            data=payload,
            headers=build_headers(config.api_key),
            method="POST",
        )
        with urlrequest.urlopen(request, timeout=2):
            pass
    except (HTTPError, URLError, OSError, ValueError) as error:
        logger.warning("Analytics delivery failed (%s).", type(error).__name__)


def deliver_events() -> None:
    while True:
        config, event_name = event_queue.get()
        try:
            send_analytics_event(config, event_name)
        finally:
            event_queue.task_done()


def track_event(event_name: str) -> None:
    global worker
    if event_name not in VALID_EVENTS:
        return

    config = get_analytics_config()
    if config is None:
        return

    with worker_lock:
        if worker is None or not worker.is_alive():
            worker = threading.Thread(target=deliver_events, name="qr-analytics", daemon=True)
            worker.start()

    try:
        event_queue.put_nowait((config, event_name))
    except Full:
        logger.debug("Analytics queue is full. Event dropped.")
