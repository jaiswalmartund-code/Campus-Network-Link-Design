from io import BytesIO
import json
from pathlib import Path
from wsgiref.util import setup_testing_defaults
from zipfile import ZipFile

from wsgi import app


ROOT = Path(__file__).resolve().parents[2]


def request(path, payload=None):
    path, _, query = path.partition("?")
    environ = {}
    setup_testing_defaults(environ)
    environ.update(PATH_INFO=path, QUERY_STRING=query)
    if payload is not None:
        data = json.dumps(payload).encode()
        environ.update(
            REQUEST_METHOD="POST", CONTENT_TYPE="application/json",
            CONTENT_LENGTH=str(len(data)),
        )
        environ["wsgi.input"] = BytesIO(data)
    response = []
    body = b"".join(app(environ, lambda status, headers: response.append((status, dict(headers)))))
    return *response[0], body


def test_hosted_page_templates_and_validated_lab():
    status, _, page = request("/")
    assert status == "200 OK" and b"CampusLink" in page
    status, _, template = request("/template/media.csv")
    assert status == "200 OK" and template == (ROOT / "data/media.csv").read_bytes()
    assert request("/template/unknown.csv")[0] == "404 Not Found"

    status, _, body = request("/api/scenario")
    baseline = json.loads(body)
    assert status == "200 OK" and baseline["stateless"]
    assert baseline["fixed_pricing"]["total"] == 88_060

    status, headers, lab = request("/download/packet-tracer-lab.pkt")
    assert status == "200 OK"
    assert "CampusLink_Validated.pkt" in headers["Content-Disposition"]
    assert lab == (ROOT / "pkt/CampusLink_Validated.pkt").read_bytes()


def test_hosted_uploads_remain_isolated_and_travel_with_downloads():
    revised = (ROOT / "data/params.csv").read_text(encoding="utf-8").replace("97000,", "90000,", 1)
    upload = {"uploads": {"params": revised}}
    status, _, body = request("/api/scenario", upload)
    assert status == "200 OK" and json.loads(body)["fixed_pricing"]["budget"] == 90_000
    assert json.loads(request("/api/scenario")[2])["budget"] == 97_000

    status, headers, body = request("/download/packet-tracer-pricing.pkt?name=Test+scenario", upload)
    assert status == "200 OK"
    assert "CampusLink_Pricing.pkt" in headers["Content-Disposition"]
    from pktlib import decode

    assert b"90,000.00" in decode(body)
    assert b"Test scenario" in decode(body)

    status, _, body = request("/download/scenario.zip", upload)
    assert status == "200 OK"
    with ZipFile(BytesIO(body)) as archive:
        assert archive.testzip() is None
        assert b"90000" in archive.read("inputs/params.csv")
        assert "results/packet_tracer_handoff.zip" in archive.namelist()

    assert request("/api/scenario", {"uploads": {"other": "invalid"}})[0] == "400 Bad Request"
