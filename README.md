# CampusLink Planner

CampusLink Planner evaluates the media, availability, and cost of a six-building campus network. It uses four CSV inputs to select compliant cable and spare circuits, test budget cuts, and generate a Cisco Packet Tracer handoff. The validated Packet Tracer lab demonstrates logical IP forwarding and OSPF failover. Python evaluates physical reach, loss, data rate, and availability.

[Final technical report](document/CampusLink_Planner_Technical_Report.pdf) · [Packet Tracer guide](document/packet_tracer_baseline.md) · [Engineering assumptions](document/assumptions.md)

## CSV inputs and datasheet workbook

| Editable input | Use |
| --- | --- |
| [`links.csv`](data/links.csv) | Building endpoints, distances, data-rate and availability targets, EMI and conduit |
| [`buildings.csv`](data/buildings.csv) | Building IDs and LAN host counts |
| [`media.csv`](data/media.csv) | Media catalogue, engineering parameters, and prices |
| [`params.csv`](data/params.csv) | Budget, sensitivity cut, and shared planning parameters |

The [datasheet workbook](data/campus_link_datasheet_values.xlsx) records the source values used to build the media catalogue. The app reads the four CSV files above. For fixed-topology pricing, change `cost_per_m`, `install_per_m`, or `fixed_cost` in `media.csv`, and `budget` or `armoured_surcharge_per_m` in `params.csv`.

## Setup

Use Python 3.11 or later. Install Cisco Packet Tracer separately to run the simulator files.

On Windows, from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe raw/app/local_dashboard.py --open-browser
```

You can also run `Launch_CampusLink.cmd` on Windows. It uses the project virtual environment when available. Keep the launcher window open while using the dashboard.

On macOS or Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python raw/app/local_dashboard.py --open-browser
```

For the optional Streamlit interface, run the following with your project Python:

```sh
python -m pip install -r raw/app/requirements-app.txt
python -m streamlit run raw/app/streamlit_app.py
```

## Use the dashboard

Upload revised CSVs under **Scenario inputs** and select **Run scenario**. The app uses the current scenario for any table you skip. When changing building IDs and link endpoints, upload the buildings and links files together. Download the scenario ZIP to save the input snapshot and results.

## Reproduce the design

Run these commands with your project Python from the repository root. Replace `python` with the virtual environment executable if you have not activated it.

```sh
python raw/main.py --data-dir data --results-dir runs/baseline --no-plots
python -m pytest raw/tests -q
```

Omit `--no-plots` to generate the line-code spectrum. Use another directory under `runs/` for each revised scenario. The supplied inputs select Cat6 on L1–L2, OM3 fibre on L3–L4, and single-mode fibre with dedicated spares on L5–L6. The baseline costs 88,060 units against 97,000. At a 15% budget cut, the 71,260-unit plan drops the L5 spare and falls below its availability target.

## Packet Tracer

- Open [CampusLink_Validated.pkt](pkt/CampusLink_Validated.pkt) in Cisco Packet Tracer for the reference routing lab. After OSPF converges, send a ping from PC-A to PC-F at `10.20.1.66`. The [lab guide](document/packet_tracer_baseline.md) lists the ports, addresses, and steps for reproducing both spare-circuit tests.
- Open [CampusLink_Pricing_Demo.pkt](pkt/CampusLink_Pricing_Demo.pkt) for a saved pricing example. For new prices, upload the edited media or parameters CSVs in the dashboard, run the scenario, and use **Packet Tracer → Fixed-topology pricing → Generate pricing lab (.pkt)**. The export updates the canvas note and retains the validated lab topology.
- For topology or addressing changes, download the generated handoff ZIP and use its wiring and IOS instructions to build and validate the changed design in Packet Tracer.

## Deploy on Vercel

Set the Vercel Root Directory to the repository root. Vercel detects the dashboard's WSGI entry point in `wsgi.py` and installs dependencies from `requirements.txt`. The hosted dashboard keeps edited CSVs in the open browser tab and includes them with each export request. Reloading the page restores the baseline.

## Repository layout

| Path | Contents |
| --- | --- |
| [`document/`](document/) | Final technical report, engineering assumptions, and simulator guide |
| [`raw/`](raw/) | Python model, dashboard source, tests, bundled export codec, and IOS configuration templates |
| [`pkt/`](pkt/) | Checked-in Packet Tracer labs and the baseline wiring and pricing reference tables |
| [`data/`](data/) | Baseline input CSVs and the workbook used to document catalogue values |
| [`results/`](results/) | Baseline result tables and plots, including fixtures used by the test suite |
| `runs/` | Local output for fresh analyses, ignored by Git |

The technical PDF records paths from the earlier project layout. Its `code/`, `app/`, `docs/`, and `packet_tracer/` references correspond to `raw/`, `raw/app/`, `document/`, and `pkt/` here. Dashboard operating instructions are in this README. The pricing demo is in `pkt/`, the IOS templates are in `raw/ios/`, and the baseline media plan, cost structure, and rejected options are in `results/`.
