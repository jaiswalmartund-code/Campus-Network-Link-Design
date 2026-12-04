"""Run CampusLink Planner locally without the optional Streamlit frontend."""

from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
import json
from pathlib import Path
import sys
from urllib.parse import parse_qs
from zipfile import ZIP_DEFLATED, ZipFile

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR.parent))
from packet_pricing import PRICING_LAB_FILENAME, SCENARIO_NAME_LIMIT, fixed_topology_pricing, pricing_lab
from packet_tracer import VALIDATED_LAB_FILENAME
from scenario import DEFAULT_DATA, read_scenario, run_scenario, scenario_artifacts
from scenario_validation import REQUIRED_COLUMNS

MAX_REQUEST_BYTES = 8 * 1024 * 1024


def scenario_payload(scenario, label):
    views = dict(scenario.tables)
    views["options"] = views["options"][[
        "link_id", "media", "loss_db", "margin_db", "snr_db", "pass_power",
        "pass_snr", "pass_rate", "pass_avail", "cost",
    ]]
    views["cut_plan"] = scenario.cut_plan
    if "valid" in scenario.cut_plan:
        cut_failures = scenario.cut_plan.loc[~scenario.cut_plan["valid"], "link_id"].tolist()
    else:
        cut_failures = []
    try:
        pricing = fixed_topology_pricing(scenario.inputs)
    except (OSError, ValueError) as error:
        pricing = {"error": str(error)}
    return {
        "label": label,
        "budget": scenario.budget,
        "total": float(views["media_plan"]["cost"].sum()),
        "links": len(scenario.inputs["links"]),
        "spares": int(views["media_plan"]["spare"].sum()),
        "missing": scenario.missing_links,
        "cut": scenario.cut,
        "cut_available": not scenario.cut_plan.empty,
        "cut_fits": scenario.cut_budget_met,
        "cut_failures": cut_failures,
        "method": scenario.method,
        "handoff": scenario.packet_tracer is not None,
        "packet_tracer_lab": scenario.packet_tracer_lab is not None,
        "fixed_pricing": pricing,
        "pricing_name_limit": SCENARIO_NAME_LIMIT,
        "tables": {
            key: json.loads(frame.to_json(orient="split", index=False, default_handler=str))
            for key, frame in views.items()
        },
    }


def scenario_from_uploads(uploads, fallback):
    if not isinstance(uploads, dict) or not uploads:
        raise ValueError("Choose at least one CSV.")
    if any(name not in REQUIRED_COLUMNS or not isinstance(text, str) for name, text in uploads.items()):
        raise ValueError("Provide CSV text in the matching upload fields.")
    frames = read_scenario(
        uploads={name: text.encode("utf-8") for name, text in uploads.items()},
        fallback=fallback,
    )
    return run_scenario(frames)


def scenario_download(scenario, path, name):
    if path == "/download/packet-tracer.zip" and scenario.packet_tracer:
        return scenario.packet_tracer, "application/zip", "packet_tracer_handoff.zip"
    if path == "/download/packet-tracer-lab.pkt" and scenario.packet_tracer_lab:
        return scenario.packet_tracer_lab, "application/octet-stream", VALIDATED_LAB_FILENAME
    if path == "/download/packet-tracer-pricing.pkt":
        pricing = fixed_topology_pricing(scenario.inputs)
        return pricing_lab(pricing, name), "application/octet-stream", PRICING_LAB_FILENAME
    if path == "/download/scenario.zip":
        buffer = BytesIO()
        with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
            for name, frame in scenario.inputs.items():
                archive.writestr(f"inputs/{name}.csv", frame.to_csv(index=False))
            for name, payload in scenario_artifacts(scenario).items():
                archive.writestr(f"results/{name}", payload)
        return buffer.getvalue(), "application/zip", "campuslink_scenario.zip"
    raise FileNotFoundError("Download not found.")


class DashboardServer(HTTPServer):
    def __init__(self, port):
        self.baseline = run_scenario(read_scenario())
        self.scenario = self.baseline
        self.label = "Project CSVs"
        self.html = (APP_DIR / "local_dashboard.html").read_bytes()
        super().__init__(("127.0.0.1", port), DashboardHandler)


class DashboardHandler(BaseHTTPRequestHandler):
    # A browser can preconnect without sending a request. Release that socket
    # so the single-request server can accept the next scenario or download.
    timeout = 5

    def valid_host(self):
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def reply(self, status, payload, content_type, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(payload)

    def json_reply(self, status, data):
        self.reply(status, json.dumps(data, allow_nan=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        if not self.valid_host():
            self.json_reply(403, {"error": "Open the dashboard on localhost."})
            return
        if self.path == "/":
            self.reply(200, self.server.html, "text/html; charset=utf-8")
        elif self.path == "/api/scenario":
            self.json_reply(200, scenario_payload(self.server.scenario, self.server.label))
        elif self.path.startswith("/download/"):
            path, _, query_string = self.path.partition("?")
            name = self.server.label
            try:
                if path == "/download/packet-tracer-pricing.pkt":
                    query = parse_qs(query_string, max_num_fields=4)
                    name = query.get("name", [name])[0].strip() or name
                self.reply(200, *scenario_download(self.server.scenario, path, name))
            except FileNotFoundError as error:
                self.json_reply(404, {"error": str(error)})
            except (OSError, ValueError) as error:
                self.json_reply(400, {"error": str(error)})
        elif self.path.startswith("/template/"):
            name = self.path.removeprefix("/template/")
            if name in {f"{key}.csv" for key in REQUIRED_COLUMNS}:
                self.reply(200, (DEFAULT_DATA / name).read_bytes(), "text/csv; charset=utf-8", name)
            else:
                self.json_reply(404, {"error": "Template not found."})
        else:
            self.json_reply(404, {"error": "Page not found."})

    def do_POST(self):
        origin = self.headers.get("Origin")
        if not self.valid_host() or (origin is not None and origin != f"http://{self.headers.get('Host')}"):
            self.json_reply(403, {"error": "Only local dashboard requests are accepted."})
            return
        if self.path != "/api/scenario":
            self.json_reply(404, {"error": "Page not found."})
            return
        if self.headers.get_content_type() != "application/json":
            self.json_reply(415, {"error": "Send a JSON request."})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = 0
        if not 0 < length <= MAX_REQUEST_BYTES:
            self.json_reply(413, {"error": "Upload up to 8 MB in total."})
            return
        try:
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("Invalid scenario request.")
            if payload.get("reset") is True:
                scenario, label = self.server.baseline, "Project CSVs"
            else:
                scenario = scenario_from_uploads(payload.get("uploads"), self.server.scenario.inputs)
                label = "Uploaded CSVs"
            response = scenario_payload(scenario, label)
        except (ValueError, OSError, ArithmeticError) as error:
            self.json_reply(400, {"error": str(error)})
            return
        self.server.scenario, self.server.label = scenario, label
        self.json_reply(200, response)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    with DashboardServer(args.port) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"CampusLink Planner running at {url}", flush=True)
        if args.open_browser:
            import webbrowser
            webbrowser.open(url)
        server.serve_forever()
