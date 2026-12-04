import sys
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "raw"))

from addressing import lan_subnets, load_buildings, point_to_point_subnets, topology_sketch


def test_point_to_point_and_lan_subnets_do_not_overlap() -> None:
    links = pd.read_csv(ROOT / "data" / "links.csv")
    buildings = load_buildings(ROOT / "data" / "buildings.csv")
    point_to_point = point_to_point_subnets(links)
    lans = lan_subnets(buildings)
    networks = list(point_to_point["subnet"]) + list(lans["subnet"])

    assert all(
        not first.overlaps(second)
        for index, first in enumerate(networks)
        for second in networks[index + 1:]
    )


def test_subnet_sizes_and_usable_addresses() -> None:
    links = pd.read_csv(ROOT / "data" / "links.csv")
    buildings = load_buildings(ROOT / "data" / "buildings.csv")
    point_to_point = point_to_point_subnets(links)
    lans = lan_subnets(buildings)

    assert all(network.prefixlen == 30 and network.num_addresses - 2 == 2 for network in point_to_point["subnet"])
    assert all(
        network.num_addresses - 2 >= int(host_count) + 1
        for network, host_count in zip(lans["subnet"], lans["lan_hosts_needed"])
    )


def test_each_gateway_is_inside_its_lan_subnet() -> None:
    buildings = load_buildings(ROOT / "data" / "buildings.csv")
    lans = lan_subnets(buildings)

    assert all(
        gateway in network
        for network, gateway in zip(lans["subnet"], lans["gateway"])
    )


def test_spare_links_appear_in_topology_sketch() -> None:
    links = pd.read_csv(ROOT / "data" / "links.csv")
    media_plan = pd.read_csv(ROOT / "results" / "media_plan.csv")
    sketch = topology_sketch(links, media_plan)
    spare_links = media_plan.loc[media_plan["spare"], "link_id"].tolist()

    assert spare_links
    for link_id in spare_links:
        assert f"[{link_id} | " in sketch
        line = next(line for line in sketch.splitlines() if f"[{link_id} | " in line)
        assert "spare=True" in line
