from io import BytesIO
import ipaddress
from pathlib import Path
import sys
from zipfile import ZipFile

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenario import read_scenario, run_scenario, scenario_artifacts


def test_uploaded_links_and_params_update_all_outputs():
    original = read_scenario()
    links = original["links"].iloc[[0, 3]].copy()
    links["link_id"] = ["001", "Tunnel"]
    params = original["params"].assign(budget=10_000, budget_cut=0.12)
    uploads = {"links": links.to_csv(index=False).encode(), "params": params.to_csv(index=False).encode()}
    result = run_scenario(read_scenario(uploads=uploads, fallback=original))
    tables = result.tables
    assert tables["media_plan"]["link_id"].tolist() == ["001", "Tunnel"]
    assert len(tables["options"]) == 2 * len(original["media"])
    assert result.budget == 10_000
    assert 12 in tables["sensitivity"]["cut_pct"].tolist()
    assert len(tables["cost_structure"]) == len(tables["primary_subnets"]) == 2
    assert "Tunnel" in result.addressing
    assert original["links"].iloc[0]["link_id"] == "L1"


def test_infeasible_and_invalid_inputs_do_not_create_a_network_bundle():
    inputs = read_scenario()
    short_cable = inputs["media"].loc[inputs["media"]["media"] == "cat6"]
    result = run_scenario({**inputs, "media": short_cable})
    assert set(result.missing_links) == {"L3", "L4", "L5", "L6"}
    assert len(result.tables["media_plan"]) == 2
    assert "packet_tracer_handoff.zip" not in scenario_artifacts(result)
    with pytest.raises(ValueError, match="does not match a building"):
        run_scenario({**inputs, "links": inputs["links"].assign(bldg_a="Missing Building")})


def test_network_export_addresses_both_spare_links():
    result = run_scenario(read_scenario())
    with ZipFile(BytesIO(result.packet_tracer)) as package:
        assert package.testzip() is None
        ports = pd.read_csv(BytesIO(package.read("wan_links.csv")))
        lan = pd.read_csv(BytesIO(package.read("lan_hosts.csv")))
        assert set(ports.loc[ports["role"] == "Spare", "link_id"]) == {"L5", "L6"}
        assert len(ports) == 8 and len(lan) == 6
        assert len([name for name in package.namelist() if name.startswith("routers/")]) == 6
        networks = [ipaddress.ip_network(value) for value in [*ports["subnet"], *lan["subnet"]]]
        assert all(not left.overlaps(right) for index, left in enumerate(networks) for right in networks[index + 1:])
        for entry in ports.to_dict("records"):
            subnet = ipaddress.ip_network(entry["subnet"])
            assert {ipaddress.ip_address(entry["ip_a"]), ipaddress.ip_address(entry["ip_b"])} == set(subnet.hosts())


def test_validated_lab_tracks_wiring_and_addressing():
    inputs = read_scenario()
    baseline = run_scenario(inputs)
    budget_only = run_scenario({**inputs, "params": inputs["params"].assign(budget=95_000)})
    changed_lan = run_scenario({**inputs, "buildings": inputs["buildings"].assign(lan_hosts_needed=90)})

    assert baseline.packet_tracer_lab
    assert budget_only.packet_tracer_lab == baseline.packet_tracer_lab
    assert changed_lan.packet_tracer
    assert changed_lan.packet_tracer_lab is None
    assert "packet_tracer_lab.pkt" in scenario_artifacts(baseline)
    assert "packet_tracer_lab.pkt" not in scenario_artifacts(changed_lan)
