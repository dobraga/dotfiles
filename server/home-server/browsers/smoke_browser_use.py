# /// script
# requires-python = ">=3.11"
# dependencies = ["browser-use==1.0.9"]
# ///
"""Smoke test: attach browser-use to Chrome/Brave already running with CDP on 127.0.0.1.

For each --port, in series: attach browser-use, open a tab on TARGET_URL through
the CDP HTTP endpoint, read its title, close the tab, call Browser.stop() and
confirm /json/version still answers (stop() must not kill the service browser).

Run with: uv run --script server/home-server/browsers/smoke_browser_use.py --port 9333
Exit 0 only when every port passes; 1 otherwise. An unreachable port is reported
as one line, without a traceback.
"""

import argparse
import asyncio
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

logger = logging.getLogger("smoke_browser_use")

HOST = "127.0.0.1"
DEFAULT_PORTS = [9222, 9223]
TARGET_URL = "https://example.com"
EXPECTED_TITLE = "Example Domain"
HTTP_TIMEOUT_S = 5.0
TITLE_TIMEOUT_S = 20.0
# Bypass any proxy from the environment: the CDP endpoint is loopback only.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_NETWORK_ERRORS = (urllib.error.URLError, OSError, ValueError)


class SmokeError(Exception):
    """Expected failure with a message for the operator."""


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    os.environ.setdefault("ANONYMIZED_TELEMETRY", "false")
    ports = _parse_ports(argv)
    return asyncio.run(_run_all(ports))


async def _run_all(ports: list[int]) -> int:
    failures = 0
    for port in ports:
        try:
            _require_listener(port)
            await _smoke_one(port)
        except SmokeError as exc:
            failures += 1
            logger.error("FAIL port %d: %s", port, exc)
            continue
        except Exception as exc:  # noqa: BLE001 - browser-use/playwright raise many unrelated types; report one line per port
            failures += 1
            logger.error("FAIL port %d: %s: %s", port, exc.__class__.__name__, exc)
            continue
        logger.info("PASS port %d", port)
    return 1 if failures else 0


async def _smoke_one(port: int) -> None:
    from browser_use import Browser

    browser = Browser(cdp_url=f"http://{HOST}:{port}")
    tab_id: str | None = None
    try:
        await browser.start()
        opened = _cdp_request(port, f"/json/new?{_encode_target()}", method="PUT")
        tab_id = opened["id"]
        title = await _wait_for_title(port, tab_id)
        if EXPECTED_TITLE not in title:
            raise SmokeError(
                f"tab title {title!r} does not contain {EXPECTED_TITLE!r} "
                f"(is {TARGET_URL} reachable from the browser?)"
            )
        logger.info("port %d: tab title %r", port, title)
    finally:
        if tab_id is not None:
            _close_tab_quietly(port, tab_id)
        await browser.stop()

    try:
        _cdp_request(port, "/json/version")
    except _NETWORK_ERRORS as exc:
        raise SmokeError(
            f"browser stopped answering on {HOST}:{port} after Browser.stop()"
        ) from exc


def _parse_ports(argv: list[str] | None) -> list[int]:
    parser = argparse.ArgumentParser(
        description="Smoke test browser-use against CDP browsers on 127.0.0.1."
    )
    parser.add_argument(
        "--port",
        type=_port_number,
        action="append",
        metavar="PORT",
        help=f"CDP port on 127.0.0.1; repeatable (default: {' '.join(map(str, DEFAULT_PORTS))})",
    )
    args = parser.parse_args(argv)
    return args.port or DEFAULT_PORTS


def _port_number(value: str) -> int:
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"not a port number: {value!r}") from exc
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError(f"port out of range: {port}")
    return port


def _encode_target() -> str:
    return urllib.parse.quote(TARGET_URL, safe=":/")


def _cdp_request(port: int, path: str, method: str = "GET") -> Any:
    request = urllib.request.Request(f"http://{HOST}:{port}{path}", method=method)
    with _OPENER.open(request, timeout=HTTP_TIMEOUT_S) as response:
        return json.loads(response.read().decode("utf-8"))


def _require_listener(port: int) -> None:
    try:
        _cdp_request(port, "/json/version")
    except _NETWORK_ERRORS as exc:
        raise SmokeError(
            f"nothing answers on {HOST}:{port} ({exc.__class__.__name__}); "
            f"start Chrome/Brave with --remote-debugging-port={port} first"
        ) from None


async def _wait_for_title(port: int, tab_id: str) -> str:
    deadline = time.monotonic() + TITLE_TIMEOUT_S
    title = ""
    while time.monotonic() < deadline:
        for tab in _cdp_request(port, "/json/list"):
            if tab.get("id") == tab_id:
                title = tab.get("title", "")
                if EXPECTED_TITLE in title:
                    return title
        await asyncio.sleep(0.5)
    return title


def _close_tab_quietly(port: int, tab_id: str) -> None:
    # The close endpoint answers plain text ("Target is closing"), not JSON.
    request = urllib.request.Request(f"http://{HOST}:{port}/json/close/{tab_id}")
    try:
        with _OPENER.open(request, timeout=HTTP_TIMEOUT_S) as response:
            response.read()
    except _NETWORK_ERRORS:
        logger.warning("could not close tab %s on port %d", tab_id, port)


if __name__ == "__main__":
    sys.exit(main())
