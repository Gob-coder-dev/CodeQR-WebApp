from __future__ import annotations

import os

from bootstrap import ensure_project_interpreter

ensure_project_interpreter()

from waitress import serve

from app import DEFAULT_CONCURRENT_RENDERS, MAX_REQUEST_BYTES, create_app


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "10000"))
    threads = int(os.environ.get("WAITRESS_THREADS", "4"))
    render_workers = int(os.environ.get("QR_MAX_CONCURRENT_RENDERS", str(DEFAULT_CONCURRENT_RENDERS)))

    serve(
        create_app(max_concurrent_renders=render_workers),
        host=host,
        port=port,
        threads=threads,
        # Waitress rejects lengths at its limit, while Flask accepts that exact size.
        max_request_body_size=MAX_REQUEST_BYTES + 1,
    )


if __name__ == "__main__":
    main()
