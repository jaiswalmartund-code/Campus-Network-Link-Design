"""Serve the dashboard as a stateless WSGI application."""

from functools import lru_cache
from http import HTTPStatus
import json
from urllib.parse import parse_qs

from .local_dashboard import (
    APP_DIR,
    DEFAULT_DATA,
    REQUIRED_COLUMNS,
    read_scenario,
    run_scenario,
    scenario_download,
    scenario_from_uploads,
    scenario_payload,
)


# Leave room below Vercel's default request body limit.
MAX_REQUEST_BYTES = 4 * 1024 * 1024


@lru_cache(maxsize=1)
def baseline_scenario():
    return run_scenario(read_scenario())


def json_response(status, data):
    return status, json.dumps(data, allow_nan=False).encode(), "application/json; charset=utf-8", None


def dispatch(environ):
    path = environ["PATH_INFO"]
    method = environ["REQUEST_METHOD"]
    if method == "GET" and path == "/":
        return HTTPStatus.OK, (APP_DIR / "local_dashboard.html").read_bytes(), "text/html; charset=utf-8", None
    if method == "GET" and path.startswith("/template/"):
        name = path.removeprefix("/template/")
        if name not in {f"{key}.csv" for key in REQUIRED_COLUMNS}:
            raise FileNotFoundError("Template not found.")
        return HTTPStatus.OK, (DEFAULT_DATA / name).read_bytes(), "text/csv; charset=utf-8", name
    is_download = path.startswith("/download/")
    if path != "/api/scenario" and not is_download:
        raise FileNotFoundError("Page not found.")
    if method not in {"GET", "POST"}:
        return json_response(HTTPStatus.METHOD_NOT_ALLOWED, {"error": "Use GET or POST."})

    scenario, label = baseline_scenario(), "Project CSVs"
    if method == "POST":
        if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
            return json_response(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Send a JSON request."})
        try:
            size = int(environ.get("CONTENT_LENGTH") or 0)
        except ValueError:
            size = 0
        if not 0 < size <= MAX_REQUEST_BYTES:
            return json_response(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Upload up to 4 MB in total."})
        data = json.loads(environ["wsgi.input"].read(size))
        if not isinstance(data, dict):
            raise ValueError("Invalid scenario request.")
        if data.get("reset") is not True:
            scenario = scenario_from_uploads(data.get("uploads"), scenario.inputs)
            label = "Uploaded CSVs"
    if is_download:
        name = label
        if path == "/download/packet-tracer-pricing.pkt":
            query = parse_qs(environ.get("QUERY_STRING", ""), max_num_fields=4)
            name = query.get("name", [label])[0].strip() or label
        return HTTPStatus.OK, *scenario_download(scenario, path, name)

    return json_response(HTTPStatus.OK, {**scenario_payload(scenario, label), "stateless": True})


def app(environ, start_response):
    try:
        status, body, content_type, filename = dispatch(environ)
    except FileNotFoundError as error:
        status, body, content_type, filename = json_response(HTTPStatus.NOT_FOUND, {"error": str(error)})
    except (ValueError, OSError, ArithmeticError) as error:
        status, body, content_type, filename = json_response(HTTPStatus.BAD_REQUEST, {"error": str(error)})
    headers = [
        ("Content-Type", content_type),
        ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"),
        ("X-Content-Type-Options", "nosniff"),
    ]
    if status == HTTPStatus.METHOD_NOT_ALLOWED:
        headers.append(("Allow", "GET, POST"))
    if filename:
        headers.append(("Content-Disposition", f'attachment; filename="{filename}"'))
    start_response(f"{status.value} {status.phrase}", headers)
    return [body]
