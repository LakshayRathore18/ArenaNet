"""Run the documented single worker until the benchmark controller sends a line."""

import sys
from threading import Thread

import uvicorn


def main() -> None:
    server = uvicorn.Server(
        uvicorn.Config(
            "app.main:app",
            host="127.0.0.1",
            port=int(sys.argv[1]),
            workers=1,
            ws="websockets",
            ws_per_message_deflate=len(sys.argv) == 2 or sys.argv[2] == "on",
            ws_max_size=512,
            ws_max_queue=16,
            ws_ping_interval=5,
            ws_ping_timeout=5,
            access_log=False,
            log_level="warning",
            timeout_graceful_shutdown=2,
        )
    )

    def stop() -> None:
        sys.stdin.readline()
        server.should_exit = True

    Thread(target=stop, daemon=True).start()
    server.run()
    if not server.started:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
