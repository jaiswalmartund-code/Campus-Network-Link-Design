# Campus VLSM Addressing Plan

Address allocations are generated from `data/links.csv`, `data/buildings.csv`, and `results/media_plan.csv` using Python's `ipaddress` module.

## Point-to-point subnets

| Link | From | To | Subnet | Router addresses | Medium | Spare |
|---|---|---|---|---|---|---|
| L1 | Bldg-A | Bldg-B | 10.10.0.0/30 | 10.10.0.1 / 10.10.0.2 | cat6 | False |
| L2 | Bldg-B | Bldg-C | 10.10.0.4/30 | 10.10.0.5 / 10.10.0.6 | cat6 | False |
| L3 | Bldg-C | Bldg-D | 10.10.0.8/30 | 10.10.0.9 / 10.10.0.10 | om3 | False |
| L4 | Bldg-D | Bldg-E | 10.10.0.12/30 | 10.10.0.13 / 10.10.0.14 | om3 | False |
| L5 | Bldg-E | Bldg-F | 10.10.0.16/30 | 10.10.0.17 / 10.10.0.18 | smf | True |
| L6 | Bldg-A | Bldg-F | 10.10.0.20/30 | 10.10.0.21 / 10.10.0.22 | smf | True |

## Building LANs

| Building | Subnet | Gateway | Usable hosts | Hosts needed | Source |
|---|---|---|---:|---:|---|
| Bldg-A | 10.20.0.0/26 | 10.20.0.1 | 62 | 50 | ASSUMPTION - team to confirm host count |
| Bldg-B | 10.20.0.64/26 | 10.20.0.65 | 62 | 50 | ASSUMPTION - team to confirm host count |
| Bldg-C | 10.20.0.128/26 | 10.20.0.129 | 62 | 50 | ASSUMPTION - team to confirm host count |
| Bldg-D | 10.20.0.192/26 | 10.20.0.193 | 62 | 50 | ASSUMPTION - team to confirm host count |
| Bldg-E | 10.20.1.0/26 | 10.20.1.1 | 62 | 50 | ASSUMPTION - team to confirm host count |
| Bldg-F | 10.20.1.64/26 | 10.20.1.65 | 62 | 50 | ASSUMPTION - team to confirm host count |

## Topology sketch

```text
Campus link topology (ASCII; no device or interface names assigned)
Bldg-A --[L1 | cat6 | spare=False | 10.10.0.0/30]-- Bldg-B
Bldg-B --[L2 | cat6 | spare=False | 10.10.0.4/30]-- Bldg-C
Bldg-C --[L3 | om3 | spare=False | 10.10.0.8/30]-- Bldg-D
Bldg-D --[L4 | om3 | spare=False | 10.10.0.12/30]-- Bldg-E
Bldg-E --[L5 | smf | spare=True | 10.10.0.16/30]-- Bldg-F
Bldg-A --[L6 | smf | spare=True | 10.10.0.20/30]-- Bldg-F
```
