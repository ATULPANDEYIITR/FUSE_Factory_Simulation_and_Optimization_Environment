"""Loopback-first HTTP server for the FUSE operator dashboard and JSON API."""

from __future__ import annotations

import json
import logging
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote, urlsplit

from . import __version__
from .models import ConfigurationError, FactoryConfig
from .optimizer import OBJECTIVES, PARETO_OBJECTIVES, optimize, pareto_frontier
from .simulator import POLICIES, simulate
from .verification import verify_schedule

LOGGER = logging.getLogger("fuse.server")
PACKAGE_ROOT = Path(__file__).resolve().parent
WEB_ROOT = PACKAGE_ROOT / "web"
EXAMPLE_FILE = PACKAGE_ROOT / "examples" / "factory.json"
MAX_REQUEST_BYTES = 2 * 1024 * 1024


def _json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")


def make_handler(
    *,
    web_root: Path = WEB_ROOT,
    example_file: Path = EXAMPLE_FILE,
) -> type[BaseHTTPRequestHandler]:
    """Build a handler class with isolated filesystem roots for testability."""

    resolved_web_root = web_root.resolve()
    resolved_example_file = example_file.resolve()

    class FuseRequestHandler(BaseHTTPRequestHandler):
        server_version = "FUSE"
        sys_version = ""

        def log_message(self, format_string: str, *args: Any) -> None:
            LOGGER.info("%s - %s", self.address_string(), format_string % args)

        def _send(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
            self.send_response(status.value)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; "
                "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, status: HTTPStatus, value: Any) -> None:
            self._send(status, _json_bytes(value), "application/json; charset=utf-8")

        def _read_json(self) -> Any:
            raw_length = self.headers.get("Content-Length")
            if raw_length is None:
                raise ValueError("Content-Length header is required.")
            try:
                length = int(raw_length)
            except ValueError as exc:
                raise ValueError("Content-Length must be a valid integer.") from exc
            if length < 0:
                raise ValueError("Content-Length cannot be negative.")
            if length > MAX_REQUEST_BYTES:
                raise OverflowError("Request body exceeds the 2 MiB limit.")
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("Request body ended before Content-Length bytes were received.")
            try:
                return json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValueError("Request body must contain valid UTF-8 JSON.") from exc

        def _scenario(self, request: Any) -> FactoryConfig:
            if not isinstance(request, dict):
                raise ValueError("Request body must be a JSON object.")
            if "scenario" not in request:
                raise ValueError("Request must contain a 'scenario' object.")
            return FactoryConfig.from_dict(request["scenario"])

        def do_GET(self) -> None:  # noqa: N802 - standard library handler API
            path = unquote(urlsplit(self.path).path)
            if path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {"status": "ok", "application": "FUSE", "version": __version__},
                )
                return
            if path == "/api/example":
                try:
                    raw = json.loads(resolved_example_file.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError) as exc:
                    LOGGER.exception("Unable to load bundled factory example")
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Factory example is unavailable."})
                    return
                self._send_json(HTTPStatus.OK, raw)
                return

            relative = "index.html" if path in ("", "/") else path.lstrip("/")
            candidate = (resolved_web_root / relative).resolve()
            try:
                candidate.relative_to(resolved_web_root)
            except ValueError:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Path is not permitted."})
                return
            if not candidate.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Resource not found."})
                return
            try:
                body = candidate.read_bytes()
            except OSError:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Resource could not be read."})
                return
            content_type, _ = mimetypes.guess_type(candidate.name)
            if content_type is None:
                content_type = "application/octet-stream"
            if content_type.startswith("text/") or content_type in ("application/javascript", "application/json"):
                content_type += "; charset=utf-8"
            self._send(HTTPStatus.OK, body, content_type)

        def do_POST(self) -> None:  # noqa: N802 - standard library handler API
            path = urlsplit(self.path).path
            if path not in ("/api/validate", "/api/simulate", "/api/optimize", "/api/pareto", "/api/verify"):
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "API endpoint not found."})
                return
            try:
                request = self._read_json()
                config = self._scenario(request)
                if path == "/api/validate":
                    result = {
                        "valid": True,
                        "machines": len(config.machines),
                        "jobs": len(config.jobs),
                        "operations": sum(len(job.operations) for job in config.jobs),
                    }
                elif path == "/api/simulate":
                    policy = request.get("policy", "spt")
                    if policy not in POLICIES:
                        raise ValueError(f"Unknown dispatch policy. Choose from: {', '.join(POLICIES)}.")
                    result = simulate(config, policy)
                elif path == "/api/optimize":
                    objective = request.get("objective", "makespan")
                    if objective not in OBJECTIVES:
                        raise ValueError(f"Unknown objective. Choose from: {', '.join(OBJECTIVES)}.")
                    policies = request.get("policies", list(POLICIES))
                    if not isinstance(policies, list) or not all(isinstance(item, str) for item in policies):
                        raise ValueError("policies must be an array of policy names.")
                    result = optimize(config, objective, policies)
                else:
                    objectives = request.get("objectives", list(PARETO_OBJECTIVES[:3]))
                    if not isinstance(objectives, list) or not all(isinstance(item, str) for item in objectives):
                        raise ValueError("objectives must be an array of metric names.")
                    policies = request.get("policies", list(POLICIES))
                    if not isinstance(policies, list) or not all(isinstance(item, str) for item in policies):
                        raise ValueError("policies must be an array of policy names.")
                    result = pareto_frontier(config, objectives, policies)
                elif path == "/api/verify":
                    result = verify_schedule(config, request.get("result"))
                self._send_json(HTTPStatus.OK, result)
            except OverflowError as exc:
                self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": str(exc)})
            except (ConfigurationError, ValueError, RuntimeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except (BrokenPipeError, ConnectionResetError):
                LOGGER.debug("Client disconnected while a response was being sent")
            except Exception:  # Keep implementation details out of API responses.
                LOGGER.exception("Unhandled FUSE API error")
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "An internal server error occurred."})

    return FuseRequestHandler


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Run the local operator UI. Network exposure is always an explicit choice."""

    if not isinstance(host, str) or not host.strip():
        raise ValueError("host must be a non-empty address.")
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("port must be an integer between 1 and 65535.")

    handler = make_handler()
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    LOGGER.info("FUSE dashboard listening at http://%s:%s", host, port)
    print(f"FUSE dashboard: http://{host}:{port}")
    print("Press Ctrl+C to stop. The default bind address is local-only (127.0.0.1).")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nFUSE server stopped.")
    finally:
        server.server_close()
