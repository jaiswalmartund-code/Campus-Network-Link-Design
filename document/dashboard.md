# CampusLink Planner

Install the dashboard dependencies using a local Python 3.11 or later:

```powershell
python -m pip install -r raw/app/requirements-app.txt
python -m streamlit run raw/app/streamlit_app.py
```

Run both commands from the project root. Create and activate a local virtual environment as described in the [repository setup](../README.md#setup).

Upload any of links.csv, media.csv, params.csv and buildings.csv. Upload related topology and building changes in the same run. The other tables come from the active scenario. CSV templates and the original project scenario are available in the sidebar. Uploaded and edited data live in the session. Download the scenario ZIP to keep the input snapshots and results.

The baseline picks the lowest-cost technically compliant media for each link and reports any budget overrun. Budget sensitivity uses the exact tiered selector for small scenarios and reports a greedy estimate for larger ones. The configured cut comes from params.csv. Supported analyst catalogue IDs are cat6, om3, smf and radio.

The **Packet Tracer** view offers the validated baseline `.pkt` when the active wiring, addressing and IOS templates match it. Open the downloaded copy in Cisco Packet Tracer to run the logical routing and failover simulation. The dashboard uses `pkt/CampusLink_Validated.pkt` as its verified reference file. Save Packet Tracer edits to a working copy. The handoff ZIP contains the active scenario’s addressing, wiring and IOS templates, including for scenarios that require a new simulator build.

### Generate a pricing lab

Upload a media CSV with updated `cost_per_m`, `install_per_m` or `fixed_cost` values. Upload a parameters CSV to change `budget` or `armoured_surcharge_per_m`. Click **Run scenario**, open **Packet Tracer**, and review **Fixed-topology pricing**. Give the scenario an optional name and select **Generate pricing lab (.pkt)**. Open the downloaded file in Packet Tracer to see the per-link costs and budget balance on the canvas.

Pricing uses the active CSV prices against `pkt/fixed_links.csv`, which records the tested link lengths, media, and spares. The export changes only the pricing note in the validated file. The application bundles the MIT-licensed [pktlib 0.3.0 wheel](https://pypi.org/project/pktlib/0.3.0/) for local file generation.


## Local dashboard without Streamlit

On Windows, double-click Launch_CampusLink.cmd in the project root. It opens the browser and keeps the server running while its terminal is open. The fallback uses the same Python scenario model, supports CSV uploads and exports the scenario and Packet Tracer handoff. It requires pandas and NumPy but does not install Streamlit.

From a Python environment that already has pandas and NumPy, you can also run:

```powershell
python raw/app/local_dashboard.py --open-browser
```
