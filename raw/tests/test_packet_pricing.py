from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from packet_pricing import fixed_topology_pricing, pricing_lab
from packet_tracer import read_validated_lab
from scenario import read_scenario


def test_price_changes_recalculate_the_same_six_links():
    inputs = read_scenario()
    baseline = fixed_topology_pricing(inputs)
    assert baseline["total"] == 88_060

    inputs["media"].loc[inputs["media"]["media"] == "smf", "cost_per_m"] += 1
    inputs["params"]["budget"] = 90_000
    inputs["links"]["length_m"] = 1
    inputs["buildings"]["lan_hosts_needed"] = 90
    revised = fixed_topology_pricing(inputs)

    assert revised["total"] == 94_060 and revised["remaining"] == -4_060
    assert [(row["link_id"], row["media"], row["spare"]) for row in revised["links"]] == [
        (row["link_id"], row["media"], row["spare"]) for row in baseline["links"]
    ]
    assert {row["link_id"]: row["spare_cost"] for row in revised["links"] if row["spare"]} == {
        "L5": 18_000, "L6": 26_400,
    }


def test_pricing_export_changes_only_the_note_in_the_verified_file():
    pricing = fixed_topology_pricing(read_scenario())
    generated = pricing_lab(pricing, "Price < test & review")
    from pktlib import decode

    raw = decode(generated)
    note = ET.fromstring(raw).findtext("PHYSICALWORKSPACE/NOTES/NOTE/TEXT")
    assert "Price &lt; test &amp; review" in note
    assert "88,060.00" in note and "8,940.00" in note
    assert re.sub(rb"  <NOTES><NOTE\b.*?</NOTE></NOTES>\n </PHYSICALWORKSPACE>",
                  b"  <NOTES/>\n </PHYSICALWORKSPACE>", raw, flags=re.DOTALL) == decode(read_validated_lab())


def test_pricing_requires_the_catalogue_for_the_fixed_media():
    inputs = read_scenario()
    inputs["media"] = inputs["media"].loc[inputs["media"]["media"] != "smf"]
    with pytest.raises(ValueError, match="SMF"):
        fixed_topology_pricing(inputs)
