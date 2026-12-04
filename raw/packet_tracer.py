"""Generate the Packet Tracer handoff and match it to the validated simulator lab."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from addressing import lan_subnets, point_to_point_subnets


VALIDATED_LAB_FILENAME = "CampusLink_Validated.pkt"
VALIDATED_LAB_PATH = Path(__file__).resolve().parents[1] / "pkt" / VALIDATED_LAB_FILENAME
VALIDATED_HANDOFF_SHA256 = "b6d46eef7285e312f49e957ed3ccdf3f9a1d5e9d3f177b7e697e3bcef518f799"
VALIDATED_LAB_SHA256 = "396e87d270d085c9c740db344fdf90019e30f0ace32990e5464e7b47442f7ed9"


def validated_packet_tracer_lab(handoff: bytes | None) -> bytes | None:
    """Return the saved lab only for the wiring, addressing and IOS templates it was built from."""
    if handoff is None:
        return None

    digest = sha256()
    with ZipFile(BytesIO(handoff)) as archive:
        # Hash the build instructions, independent of ZIP timestamps, README text and OS line endings.
        for name in sorted(entry for entry in archive.namelist() if entry != "README.md"):
            content = archive.read(name).replace(b"\r\n", b"\n")
            digest.update(name.encode("utf-8") + b"\0" + content + b"\0")
    if digest.hexdigest() != VALIDATED_HANDOFF_SHA256:
        return None

    return read_validated_lab()


def read_validated_lab() -> bytes | None:
    """Read the checksum-verified reference without modifying the saved simulator file."""
    try:
        lab = VALIDATED_LAB_PATH.read_bytes()
    except OSError:
        return None
    return lab if sha256(lab).hexdigest() == VALIDATED_LAB_SHA256 else None


def packet_tracer_bundle(links: pd.DataFrame, buildings: pd.DataFrame, plan: pd.DataFrame) -> bytes:
    """Export one LAN per building and a separately addressed routed spare where selected."""
    lans = lan_subnets(buildings)
    plan_by_link = plan.set_index("link_id")
    primary = links[["link_id", "bldg_a", "bldg_b"]].sort_values("link_id").reset_index(drop=True)
    spare = primary[primary["link_id"].map(plan_by_link["spare"])].copy()
    circuits = pd.concat([primary.assign(role="Primary"), spare.assign(role="Spare")], ignore_index=True)
    numbered = circuits.assign(link_id=range(len(circuits)))
    allocations = point_to_point_subnets(numbered)
    interfaces = {name: [] for name in lans["building"]}
    wiring = []
    for circuit_id, allocation in enumerate(allocations.to_dict("records"), 1):
        circuit = circuits.iloc[circuit_id - 1]
        selected = plan_by_link.loc[circuit["link_id"]]
        role = circuit["role"]
        port = f"<WAN-{circuit_id:02}>"
        for side in ("from", "to"):
            interfaces[allocation[side]].append((port, allocation[f"router_{side}"], 25 if role == "Spare" else 10))
        wiring.append({
            "link_id": circuit["link_id"], "role": role, "medium": selected["media"],
            "building_a": allocation["from"], "placeholder_a": port, "ip_a": str(allocation["router_from"]),
            "building_b": allocation["to"], "placeholder_b": port, "ip_b": str(allocation["router_to"]),
            "subnet": str(allocation["subnet"]), "mask": "255.255.255.252",
        })

    configs, lan_rows = {}, []
    for index, row in enumerate(lans.to_dict("records"), 1):
        name = row["building"]
        gateway = row["gateway"]
        mask = row["subnet"].netmask
        hostname = f"Campus-R{index:02}"
        lan_rows.append({
            "building": name, "router": hostname, "lan_placeholder": "<LAN>",
            "subnet": str(row["subnet"]), "gateway": str(gateway),
            "example_pc": str(gateway + 1), "mask": str(mask),
        })
        config = [
            "enable", "configure terminal", f"hostname {hostname}",
            "interface <LAN>", f" ip address {gateway} {mask}", " no shutdown", " exit",
        ]
        for port, address, cost in interfaces[name]:
            config.extend([f"interface {port}", f" ip address {address} 255.255.255.252",
                           f" ip ospf cost {cost}", " no shutdown", " exit"])
        config.extend(["router ospf 1", f" router-id {gateway}", " passive-interface <LAN>",
                       f" network {gateway} 0.0.0.0 area 0"])
        config.extend(f" network {address} 0.0.0.0 area 0" for _, address, _ in interfaces[name])
        config.extend([" exit", "end", "copy running-config startup-config"])
        configs[f"routers/{hostname}.txt"] = "\n".join(config) + "\n"

    neighbors = {name: set() for name in interfaces}
    for row in wiring:
        neighbors[row["building_a"]].add(row["building_b"])
        neighbors[row["building_b"]].add(row["building_a"])
    pending = [next(iter(neighbors))]
    visited = set()
    while pending:
        name = pending.pop()
        if name not in visited:
            visited.add(name)
            pending.extend(neighbors[name] - visited)

    notes = [
        "# CampusLink Planner — Packet Tracer handoff",
        "",
        "Deployment templates generated from the selected scenario. A Packet Tracer .pkt and simulator test results must be created in Packet Tracer.",
        "",
        "1. Create one router, LAN switch and test PC per building from lan_hosts.csv.",
        "2. Choose router hardware with one routed LAN port and one routed WAN port per entry for that building in wan_links.csv. Add compatible modules while powered down if required. A multilayer switch can be substituted if you enable ip routing and convert the selected ports to routed ports with no switchport.",
        "3. Cable every row in wan_links.csv with a separate port at each end. Cat6 uses copper. For OM3 and single-mode links use supported fibre ports/modules, or document a simulator-only Ethernet substitute where the device lacks matching optics.",
        "4. In each router file replace <LAN> and each <WAN-nn> with the actual local interface name before pasting. Accept the destination filename when Cisco IOS prompts. Configure each PC with the example IP, mask and gateway in lan_hosts.csv.",
        "5. Confirm connected interfaces with show ip interface brief and OSPF adjacencies with show ip ospf neighbor. Use show ip route and ping between PCs on different LANs. Record actual outputs and screenshots.",
        "6. For each spare listed below, ping across the pair, shut only the primary port, wait for OSPF to converge, then confirm reachability and the forwarding interface using show ip route and traceroute. Restore it with no shutdown and repeat.",
        "7. Save the topology as CampusLink_Planner.pkt and retain the connectivity and failover evidence for the report.",
        "",
        "OSPF area 0 uses cost 10 on each primary and 25 on each spare. This prefers the direct spare over the five-hop primary detour in the default ring. For modified topologies, confirm the actual path with traceroute.",
        "Packet Tracer validates logical connectivity and failover. Real cable reach, optical loss and availability are evaluated by the Python model.",
    ]
    if len(visited) != len(neighbors):
        notes.append("Warning: the CSV topology is disconnected. End-to-end reachability across all buildings is impossible until the topology is connected.")
    if any(row["medium"] == "radio" for row in wiring):
        notes.append("Radio links need a compatible wireless bridge in Packet Tracer or a documented logical Ethernet substitute.")
    notes.extend(["", "## Spare checks"])
    notes.extend(
        f"- {row['link_id']}: {row['building_a']} to {row['building_b']}, spare subnet {row['subnet']}."
        for row in wiring if row["role"] == "Spare"
    )
    if spare.empty:
        notes.append("This selected scenario has no dedicated spare links.")
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        archive.writestr("README.md", "\n".join(notes) + "\n")
        archive.writestr("wan_links.csv", pd.DataFrame(wiring).to_csv(index=False))
        archive.writestr("lan_hosts.csv", pd.DataFrame(lan_rows).to_csv(index=False))
        for filename, config in configs.items():
            archive.writestr(filename, config)
    return buffer.getvalue()
