"""Generate reproducible VLSM addressing artifacts for the campus links."""

import ipaddress
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_buildings(path: str | Path) -> pd.DataFrame:
    """Load and validate building LAN host requirements from a CSV file."""
    frame = pd.read_csv(path)
    required = {"building", "lan_hosts_needed", "source"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"{path} is missing required columns: {', '.join(sorted(missing))}")
    if frame.empty:
        raise ValueError(f"{path} must contain at least one building")
    frame = frame.copy()
    frame["lan_hosts_needed"] = pd.to_numeric(frame["lan_hosts_needed"], errors="raise")
    if (frame["lan_hosts_needed"] < 0).any():
        raise ValueError("lan_hosts_needed must be non-negative")
    if frame["building"].duplicated().any():
        raise ValueError("building names must be unique")
    return frame


def point_to_point_subnets(
    links_df: pd.DataFrame,
    base: str = "10.10.0.0/16",
) -> pd.DataFrame:
    """Allocate /30 subnets in link_id order and assign one router address to each end."""
    required = {"link_id", "bldg_a", "bldg_b"}
    missing = required - set(links_df.columns)
    if missing:
        raise ValueError(f"links_df is missing required columns: {', '.join(sorted(missing))}")
    network = ipaddress.ip_network(base, strict=True)
    if network.version != 4 or network.prefixlen > 30:
        raise ValueError("point-to-point base must be an IPv4 network no smaller than /30")

    allocations = []
    for subnet, (_, link) in zip(
        network.subnets(new_prefix=30),
        links_df.sort_values("link_id").iterrows(),
    ):
        hosts = list(subnet.hosts())
        allocations.append({
            "link_id": link["link_id"],
            "from": link["bldg_a"],
            "to": link["bldg_b"],
            "subnet": subnet,
            "router_from": hosts[0],
            "router_to": hosts[1],
        })
    if len(allocations) != len(links_df):
        raise ValueError(f"{base} does not have enough /30 subnets for all links")
    return pd.DataFrame(allocations)


def lan_subnets(
    buildings_df: pd.DataFrame,
    base: str = "10.20.0.0/16",
) -> pd.DataFrame:
    """Allocate smallest-fitting LANs largest-first and return rows in building order."""
    required = {"building", "lan_hosts_needed"}
    missing = required - set(buildings_df.columns)
    if missing:
        raise ValueError(f"buildings_df is missing required columns: {', '.join(sorted(missing))}")
    network = ipaddress.ip_network(base, strict=True)
    if network.version != 4:
        raise ValueError("LAN base must be an IPv4 network")

    requests = []
    for _, building in buildings_df.iterrows():
        addresses_needed = int(building["lan_hosts_needed"]) + 1
        prefix = next(
            (
                candidate
                for candidate in range(network.max_prefixlen, network.prefixlen - 1, -1)
                if (1 << (network.max_prefixlen - candidate)) - 2 >= addresses_needed
            ),
            None,
        )
        if prefix is None:
            raise ValueError(
                f"LAN for {building['building']} needs {addresses_needed} usable addresses, "
                f"which cannot fit within {base}"
            )
        requests.append((prefix, str(building["building"]), int(building["lan_hosts_needed"])))

    free_blocks = [network]
    allocations = []
    for prefix, building_name, host_count in sorted(requests, key=lambda item: (item[0], item[1])):
        for index, block in enumerate(free_blocks):
            if block.prefixlen <= prefix:
                free_blocks.pop(index)
                while block.prefixlen < prefix:
                    first, second = block.subnets(prefixlen_diff=1)
                    block = first
                    free_blocks.append(second)
                    free_blocks.sort(key=lambda subnet: int(subnet.network_address))
                hosts = list(block.hosts())
                allocations.append({
                    "building": building_name,
                    "subnet": block,
                    "gateway": hosts[0],
                    "usable_hosts": block.num_addresses - 2,
                    "lan_hosts_needed": host_count,
                })
                break
        else:
            raise ValueError(f"{base} does not have enough address space for all building LANs")

    return pd.DataFrame(allocations).sort_values("building").reset_index(drop=True)


def topology_sketch(links_df: pd.DataFrame, media_plan_df: pd.DataFrame) -> str:
    """Render an ASCII topology listing each link, selected medium, spare flag, and subnet."""
    subnets = point_to_point_subnets(links_df)
    required = {"link_id", "media", "spare"}
    missing = required - set(media_plan_df.columns)
    if missing:
        raise ValueError(f"media_plan_df is missing required columns: {', '.join(sorted(missing))}")
    plan = media_plan_df[["link_id", "media", "spare"]]
    merged = subnets.merge(plan, on="link_id", how="left", validate="one_to_one")
    if merged[["media", "spare"]].isna().any().any():
        raise ValueError("media_plan_df must contain a medium and spare flag for every link")
    lines = ["Campus link topology (ASCII; no device or interface names assigned)"]
    for _, row in merged.iterrows():
        lines.append(
            f"{row['from']} --[{row['link_id']} | {row['media']} | "
            f"spare={bool(row['spare'])} | {row['subnet']}]-- {row['to']}"
        )
    return "\n".join(lines)


def address_markdown(links: pd.DataFrame, buildings: pd.DataFrame, plan: pd.DataFrame) -> str:
    """Render the addressing plan for the supplied scenario."""
    point_to_point = point_to_point_subnets(links)
    lans = lan_subnets(buildings)

    lines = [
        "# Campus VLSM Addressing Plan",
        "",
        "Address allocations are generated from `data/links.csv`, `data/buildings.csv`, "
        "and `results/media_plan.csv` using Python's `ipaddress` module.",
        "",
        "## Point-to-point subnets",
        "",
        "| Link | From | To | Subnet | Router addresses | Medium | Spare |",
        "|---|---|---|---|---|---|---|",
    ]
    plan_by_link = plan.set_index("link_id")
    for _, row in point_to_point.iterrows():
        selected = plan_by_link.loc[row["link_id"]]
        lines.append(
            f"| {row['link_id']} | {row['from']} | {row['to']} | {row['subnet']} | "
            f"{row['router_from']} / {row['router_to']} | {selected['media']} | "
            f"{bool(selected['spare'])} |"
        )
    lines.extend([
        "",
        "## Building LANs",
        "",
        "| Building | Subnet | Gateway | Usable hosts | Hosts needed | Source |",
        "|---|---|---|---:|---:|---|",
    ])
    sources = buildings.set_index("building")["source"]
    for _, row in lans.iterrows():
        lines.append(
            f"| {row['building']} | {row['subnet']} | {row['gateway']} | "
            f"{row['usable_hosts']} | {row['lan_hosts_needed']} | {sources[row['building']]} |"
        )
    lines.extend(["", "## Topology sketch", "", "```text"])
    lines.extend(topology_sketch(links, plan).splitlines())
    lines.extend(["```", ""])

    return "\n".join(lines)


def write_address_table(out_path: str | Path) -> Path:
    """Write the default project addressing plan for existing callers."""
    links = pd.read_csv(PROJECT_ROOT / "data" / "links.csv")
    buildings = load_buildings(PROJECT_ROOT / "data" / "buildings.csv")
    plan = pd.read_csv(PROJECT_ROOT / "results" / "media_plan.csv")
    output = Path(out_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(address_markdown(links, buildings, plan), encoding="utf-8")
    return output
