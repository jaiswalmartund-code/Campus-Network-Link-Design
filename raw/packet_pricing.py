"""Price the fixed CampusLink design and write its pricing note to a new .pkt."""

from html import escape
from math import isfinite
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

import pandas as pd

from packet_tracer import VALIDATED_LAB_PATH, read_validated_lab
from selection import option_cost


PRICING_LAB_FILENAME = "CampusLink_Pricing.pkt"
SCENARIO_NAME_LIMIT = 48
_CODEC_WHEEL = Path(__file__).with_name("vendor") / "pktlib-0.3.0-py3-none-any.whl"
_PRICE_COLUMNS = ("cost_per_m", "install_per_m", "fixed_cost")
_MEDIA_NAMES = {"cat6": "Cat6", "om3": "OM3", "smf": "Single-mode fibre"}
_NOTE_SLOT = b"  <NOTES/>\n </PHYSICALWORKSPACE>"


def fixed_topology_pricing(inputs: dict[str, pd.DataFrame]) -> dict:
    """Apply only the active catalogue prices and budget to the verified topology."""
    locked = pd.read_csv(VALIDATED_LAB_PATH.with_name("fixed_links.csv"))
    catalogue = inputs["media"].set_index("media")
    missing = sorted(set(locked["media"]) - set(catalogue.index))
    if missing:
        raise ValueError("The fixed lab needs prices for " + ", ".join(name.upper() for name in missing) + ".")

    params = inputs["params"].iloc[0]
    links = locked.join(catalogue.loc[:, list(_PRICE_COLUMNS)], on="media")
    links["armoured_surcharge_per_m"] = params["armoured_surcharge_per_m"]
    rows = []
    for _, link in links.iterrows():
        base_cost = option_cost(link, use_spare=False)
        total_cost = option_cost(link, use_spare=bool(link["spare"]))
        rows.append({
            "link_id": link["link_id"],
            "bldg_a": link["bldg_a"],
            "bldg_b": link["bldg_b"],
            "media": _MEDIA_NAMES[link["media"]],
            "spare": bool(link["spare"]),
            "base_cost": base_cost,
            "spare_cost": total_cost - base_cost,
            "total": total_cost,
        })
    budget = float(params["budget"])
    total = sum(row["total"] for row in rows)
    if not isfinite(total):
        raise ValueError("The fixed lab cost exceeds the supported numeric range.")
    return {"budget": budget, "total": total, "remaining": budget - total, "links": rows}


def pricing_lab(pricing: dict, name: str) -> bytes:
    """Insert only a visual note into the locked lab's empty note slot."""
    name = name.strip()
    if len(name) > SCENARIO_NAME_LIMIT or not name.isprintable():
        raise ValueError(f"Enter a scenario name of 1–{SCENARIO_NAME_LIMIT} printable characters.")
    template = read_validated_lab()
    if template is None:
        raise ValueError("The verified Packet Tracer reference file is unavailable.")
    if not _CODEC_WHEEL.is_file():
        raise ValueError("The bundled Packet Tracer export library is unavailable.")

    # The pinned, pure-Python wheel lets the standalone dashboard export offline.
    wheel = str(_CODEC_WHEEL)
    if wheel not in sys.path:
        sys.path.insert(0, wheel)
    import pktlib

    raw = pktlib.decode(template)
    if raw.count(_NOTE_SLOT) != 1:
        raise ValueError("The verified lab does not have the expected pricing note location.")

    def amount(value):
        return f"{value:,.2f}"

    lines = "".join(
        f'<tr><td>{link["link_id"]} {link["bldg_a"].removeprefix("Bldg-")}–{link["bldg_b"].removeprefix("Bldg-")}</td>'
        f'<td>{link["media"]}'
        f'{" ×2 (spare)" if link["spare"] else ""}</td>'
        f'<td align="right">{amount(link["total"])}</td></tr>'
        for link in pricing["links"]
    )
    gap = pricing["remaining"]
    budget_status = "Remaining" if gap >= 0 else "Over budget"
    note_html = (
        '<table width="350" cellspacing="0" cellpadding="1" style="background-color:#f1f5fb;color:#182b49;">'
        '<tr><td colspan="3" style="background-color:#dceafe;"><b>CampusLink pricing</b></td></tr>'
        f'<tr><td colspan="3">{escape(name)} · Cost units</td></tr>'
        f'{lines}'
        f'<tr><td colspan="3"><b>Plan {amount(pricing["total"])}</b> · Budget {amount(pricing["budget"])}</td></tr>'
        f'<tr><td colspan="3">{budget_status} {amount(abs(gap))}</td></tr></table>'
    )
    network = pktlib.Network(ET.fromstring(raw), seed=6, strict=False)
    note = network.note(note_html, (348, 148), html=True)
    notes = b"  <NOTES>" + ET.tostring(note.el, encoding="utf-8") + b"</NOTES>\n </PHYSICALWORKSPACE>"
    # Preserve the original XML bytes for devices, cables, configurations and settings.
    return pktlib.encode(raw.replace(_NOTE_SLOT, notes, 1))
