"""CampusLink Planner dashboard."""

from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd
import streamlit as st

SOURCE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE_DIR))
from packet_pricing import PRICING_LAB_FILENAME, SCENARIO_NAME_LIMIT, fixed_topology_pricing, pricing_lab
from packet_tracer import VALIDATED_LAB_FILENAME
from scenario import DEFAULT_DATA, read_scenario, run_scenario, scenario_artifacts
from scenario_validation import REQUIRED_COLUMNS

st.set_page_config(page_title="CampusLink Planner", page_icon="🌐", layout="wide")
st.markdown("""
<style>
[data-testid="stMainBlockContainer"] {max-width: 1280px; padding-top: 2.4rem;}
[data-testid="stSidebar"] {border-right: 1px solid #dce5eb;}
[data-testid="stMetric"] {padding: .85rem 1rem; border: 1px solid #dce5eb;
    background: #fff; border-radius: .7rem;}
[data-testid="stMetricValue"] {font-size: clamp(1.3rem, 2.3vw, 1.9rem);}
[data-baseweb="tab-list"] {gap: .6rem;}
</style>
""", unsafe_allow_html=True)

MEDIA_NAMES = {"cat6": "Cat6 copper", "om3": "OM3 multimode", "smf": "Single-mode fibre", "radio": "Radio"}
INPUT_LABELS = {"links": "Campus links", "media": "Media catalogue", "params": "Model parameters", "buildings": "Buildings"}


@st.cache_data(show_spinner=False, max_entries=8)
def calculate(tables):
    return run_scenario(tables)


def apply_scenario(tables, label):
    with st.spinner("Calculating the scenario…"):
        try:
            result = calculate(tables)
        except (ValueError, OSError, ArithmeticError) as error:
            st.error(str(error))
            return False
    st.session_state["scenario"] = result
    st.session_state["scenario_name"] = label
    st.session_state["generation"] += 1
    return True


def show_table(frame):
    st.dataframe(frame, width="stretch", hide_index=True)


def friendly_media(frame):
    display = frame.copy()
    if "media" in display:
        display["media"] = display["media"].map(MEDIA_NAMES).fillna(display["media"])
    return display


def results_zip(scenario):
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        for name, frame in scenario.inputs.items():
            archive.writestr(f"inputs/{name}.csv", frame.to_csv(index=False))
        for filename, payload in scenario_artifacts(scenario).items():
            archive.writestr(f"results/{filename}", payload)
    return buffer.getvalue()


st.title("CampusLink Planner")
st.caption("Campus network media selection, budget analysis and Packet Tracer handoff")

if "scenario" not in st.session_state:
    st.session_state["generation"] = 0
    try:
        initial_tables = read_scenario()
    except ValueError as error:
        st.error(str(error))
        st.stop()
    if not apply_scenario(initial_tables, "Project CSVs"):
        st.stop()

with st.sidebar:
    st.header("Scenario inputs")
    st.caption("Upload any of the four CSVs. Other tables are taken from the active scenario.")
    with st.form("uploads", clear_on_submit=True):
        uploads = {
            name: st.file_uploader(f"{name}.csv", type="csv", key=f"upload_{name}",
                                   help=INPUT_LABELS[name])
            for name in REQUIRED_COLUMNS
        }
        submitted = st.form_submit_button("Run uploaded CSVs", type="primary", width="stretch")
    if submitted:
        replacement = {name: file.getvalue() for name, file in uploads.items() if file is not None}
        if not replacement:
            st.warning("Choose at least one CSV.")
        else:
            try:
                tables = read_scenario(uploads=replacement, fallback=st.session_state["scenario"].inputs)
            except ValueError as error:
                st.error(str(error))
            else:
                if apply_scenario(tables, "Uploaded CSVs"):
                    st.success("Scenario updated.")
    if st.button("Reload project CSVs", width="stretch"):
        try:
            tables = read_scenario()
        except ValueError as error:
            st.error(str(error))
        else:
            apply_scenario(tables, "Project CSVs")
    st.divider()
    with st.expander("CSV templates and backups"):
        for name, label in INPUT_LABELS.items():
            st.download_button(label, (DEFAULT_DATA / f"{name}.csv").read_bytes(),
                               file_name=f"{name}.csv", mime="text/csv", key=f"template_{name}")
        backups = sorted((DEFAULT_DATA / "backups").glob("*.????????-??????.csv"), reverse=True)
        if backups:
            backup = st.selectbox("Load a saved CSV backup", backups, format_func=lambda path: path.name)
            if st.button("Run with selected backup"):
                name = backup.name.split(".", 1)[0]
                if name in REQUIRED_COLUMNS:
                    try:
                        tables = read_scenario(uploads={name: backup.read_bytes()},
                                               fallback=st.session_state["scenario"].inputs)
                    except (ValueError, OSError) as error:
                        st.error(str(error))
                    else:
                        apply_scenario(tables, "Backup scenario")

scenario = st.session_state["scenario"]
tables = scenario.tables
plan = tables["media_plan"]
total = float(plan["cost"].sum())
gap = scenario.budget - total
st.caption(f"Active scenario · {st.session_state['scenario_name']}")
columns = st.columns(4)
columns[0].metric("Selected-link cost", f"{total:,.0f}")
columns[1].metric("Budget", f"{scenario.budget:,.0f}")
columns[2].metric("Links with a feasible medium", f"{len(plan)} / {len(scenario.inputs['links'])}")
columns[3].metric("Spare links", int(plan["spare"].sum()))
if scenario.missing_links:
    st.error("No compliant medium for " + ", ".join(scenario.missing_links) + ". The plan below is partial.")
elif gap < 0:
    st.warning(f"The technically feasible plan exceeds the budget by {-gap:,.2f}.")
else:
    st.success(f"All links meet the model requirements, with {gap:,.2f} remaining in the budget.")

plan_tab, budget_tab, options_tab, network_tab, inputs_tab = st.tabs([
    "Media plan", "Budget analysis", "Options and checks", "Packet Tracer", "Input tables",
])
with plan_tab:
    st.subheader("Selected media")
    show_table(friendly_media(plan))
    st.subheader("Cost breakdown")
    show_table(tables["cost_structure"])
    st.download_button("Download scenario inputs and results", results_zip(scenario),
                       "campuslink_scenario.zip", "application/zip")

with budget_tab:
    st.subheader("Budget sensitivity")
    sweep = tables["sensitivity"]
    if sweep.empty:
        st.info("Budget sensitivity is unavailable for this large scenario with infeasible links.")
    else:
        at_cut = scenario.cut_plan
        failed = ", ".join(at_cut.loc[~at_cut["valid"], "link_id"]) if "valid" in at_cut else ""
        st.caption(f"{scenario.method} · Configured cut: {scenario.cut:.1%}")
        if not scenario.cut_budget_met:
            st.warning("The returned plan still exceeds the reduced budget.")
        elif failed:
            st.warning(f"Links below a modeled requirement at the configured cut: {failed}.")
        else:
            st.success("The configured cut plan fits the budget and meets the modeled requirements.")
        st.line_chart(sweep.set_index("cut_pct")[["budget", "total_cost"]],
                      x_label="Budget cut (%)", y_label="Cost units")
        show_table(sweep)
        with st.expander("Plan at the configured cut"):
            show_table(friendly_media(at_cut))

with options_tab:
    st.subheader("Evaluated alternatives")
    options = tables["options"]
    chosen_link = st.selectbox("Link", options["link_id"].drop_duplicates(), index=None, placeholder="All links")
    if chosen_link is not None:
        options = options[options["link_id"] == chosen_link]
    show_table(friendly_media(options[[
        "link_id", "media", "loss_db", "margin_db", "snr_db", "pass_power", "pass_snr",
        "pass_rate", "pass_avail", "cost", "line_code",
    ]]))
    st.subheader("Rejected alternatives")
    rejected = tables["rejected"]
    show_table(friendly_media(rejected if chosen_link is None else rejected[rejected["link_id"] == chosen_link]))
    st.subheader("Checks for the current run")
    show_table(tables["scenario_checks"])

with network_tab:
    st.subheader("Fixed-topology pricing")
    try:
        pricing = fixed_topology_pricing(scenario.inputs)
    except (OSError, ValueError) as error:
        st.info(str(error))
    else:
        st.caption("The lab uses the active catalogue prices and budget with the tested six-building design.")
        cost, budget, balance = st.columns(3)
        cost.metric("Plan cost", f"{pricing['total']:,.2f}")
        budget.metric("Budget", f"{pricing['budget']:,.2f}")
        gap = pricing["remaining"]
        balance.metric("Remaining" if gap >= 0 else "Over budget", f"{abs(gap):,.2f}")
        name = st.text_input("Scenario name", max_chars=SCENARIO_NAME_LIMIT,
                             placeholder=st.session_state["scenario_name"]).strip() or st.session_state["scenario_name"]
        st.download_button("Generate pricing lab (.pkt)", lambda: pricing_lab(pricing, name),
                           PRICING_LAB_FILENAME, "application/octet-stream", type="primary", on_click="ignore")
        show_table(pd.DataFrame(pricing["links"]).drop(columns="spare"))
    st.subheader("Network addressing")
    if scenario.packet_tracer_lab is not None:
        st.download_button("Download validated Packet Tracer lab (.pkt)", scenario.packet_tracer_lab,
                           VALIDATED_LAB_FILENAME, "application/octet-stream", type="primary")
        st.caption("The validated lab matches this scenario’s wiring and addressing. Open the downloaded .pkt in Cisco Packet Tracer to run the simulation.")
    elif scenario.packet_tracer is not None:
        st.info("A validated lab is unavailable for this scenario. Use the handoff to build and test it.")
    for heading, key in (("Primary links", "primary_subnets"), ("Building LANs", "building_lans")):
        st.markdown(f"**{heading}**")
        frame = tables[key].copy()
        for name in ("subnet", "router_from", "router_to", "gateway"):
            if name in frame:
                frame[name] = frame[name].astype(str)
        show_table(frame)
    if scenario.packet_tracer:
        st.download_button("Download Packet Tracer handoff", scenario.packet_tracer,
                           "CampusLink_Packet_Tracer_Handoff.zip", "application/zip")
        st.caption("Wiring and IOS templates for primary and spare links.")
    else:
        st.info("Resolve infeasible links to export a complete Packet Tracer handoff.")

with inputs_tab:
    st.subheader("Active input tables")
    edit = st.toggle("Edit this scenario")
    if edit:
        generation = st.session_state["generation"]
        with st.form(f"editor_{generation}"):
            frames = {}
            for name, label in INPUT_LABELS.items():
                st.markdown(f"**{label}**")
                frames[name] = st.data_editor(scenario.inputs[name], key=f"editor_{generation}_{name}",
                                              num_rows="fixed" if name == "params" else "dynamic",
                                              width="stretch", hide_index=True)
            if st.form_submit_button("Apply edits and run", type="primary"):
                if apply_scenario(frames, "Edited scenario"):
                    st.rerun()
    else:
        for name, label in INPUT_LABELS.items():
            with st.expander(label):
                show_table(scenario.inputs[name])
