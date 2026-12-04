"""Calculate a complete, independent campus-link scenario from four CSV tables."""

from dataclasses import dataclass
from io import BytesIO
import json
from pathlib import Path

import pandas as pd

from addressing import address_markdown, lan_subnets, point_to_point_subnets
from cost_report import _cost_structure, _valid_plan
from linecode import apply_line_codes
from load import _parse_bool
from packet_tracer import packet_tracer_bundle, validated_packet_tracer_lab
from physics import evaluate_options
from reliability import evaluate_availability
from scenario_validation import NUMERIC_COLUMNS, REQUIRED_COLUMNS, validate_inputs
from selection import add_costs, rejection_log, select_plan_greedy, select_plan_tiered

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = PROJECT_ROOT / "data"
EXACT_STATE_LIMIT = 300_000
PACKET_TRACER_LAB_EXPORT = "packet_tracer_lab.pkt"


@dataclass
class Scenario:
    inputs: dict[str, pd.DataFrame]
    tables: dict[str, pd.DataFrame]
    budget: float
    cut: float
    cut_plan: pd.DataFrame
    cut_budget_met: bool
    missing_links: tuple[str, ...]
    method: str
    addressing: str
    packet_tracer: bytes | None
    packet_tracer_lab: bytes | None = None


def read_scenario(
    data_dir: Path = DEFAULT_DATA,
    uploads: dict[str, bytes] | None = None,
    *,
    fallback: dict[str, pd.DataFrame] | None = None,
) -> dict[str, pd.DataFrame]:
    """Use uploaded CSVs where supplied and project CSVs for the other tables."""
    inputs = {}
    for name in REQUIRED_COLUMNS:
        if fallback is not None and (not uploads or name not in uploads):
            inputs[name] = fallback[name]
            continue
        source = BytesIO(uploads[name]) if uploads and name in uploads else data_dir / f"{name}.csv"
        try:
            inputs[name] = pd.read_csv(source, dtype={
                "link_id": "string", "bldg_a": "string", "bldg_b": "string",
                "building": "string", "media": "string", "source": "string",
            }, keep_default_na=False, encoding="utf-8-sig")
        except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
            raise ValueError(f"{name}.csv: {error}") from error
    return inputs


def run_scenario(frames: dict[str, pd.DataFrame]) -> Scenario:
    """Validate and calculate all dashboard outputs before replacing an active run."""
    inputs = {name: frames[name].reset_index(drop=True).copy() for name in REQUIRED_COLUMNS}
    for name, frame in inputs.items():
        for column in set(REQUIRED_COLUMNS[name]) - set(NUMERIC_COLUMNS[name]):
            if column in frame and column not in {"emi_heavy", "has_conduit"}:
                frame[column] = frame[column].astype("string").str.strip()
        if name == "media" and "media" in frame:
            frame["media"] = frame["media"].str.lower()
    problems = validate_inputs(**inputs)
    if problems:
        raise ValueError("\n".join(problems))
    for name, frame in inputs.items():
        inputs[name] = frame.loc[:, list(REQUIRED_COLUMNS[name])].copy()
        for column in NUMERIC_COLUMNS[name]:
            inputs[name][column] = pd.to_numeric(frame[column])
    links, media, params, buildings = (inputs[name] for name in REQUIRED_COLUMNS)
    for column in ("emi_heavy", "has_conduit"):
        links[column] = [_parse_bool(value, column, i + 2) for i, value in enumerate(links[column])]
    lans = lan_subnets(buildings)
    wan = point_to_point_subnets(links)

    options = evaluate_availability(apply_line_codes(evaluate_options(links, media, params), params), params)
    costed = add_costs(options)
    valid_plan = _valid_plan(costed)
    missing = tuple(sorted(set(links["link_id"]) - set(valid_plan["link_id"])))
    budget = float(params.iloc[0]["budget"])
    cut = float(params.iloc[0]["budget_cut"])
    plan = valid_plan.merge(
        links[["link_id", "bldg_a", "bldg_b", "target_mbps"]], on="link_id", validate="one_to_one"
    ).merge(costed[["link_id", "media", "line_code"]], on=["link_id", "media"], validate="one_to_one")
    plan["duplex"] = "full"
    plan = plan.rename(columns={"target_mbps": "rate_mbps"})[
        ["link_id", "bldg_a", "bldg_b", "media", "rate_mbps", "duplex", "line_code", "spare", "cost"]
    ]
    addresses = "" if missing else address_markdown(links, buildings, plan)
    handoff = None if missing else packet_tracer_bundle(links, buildings, plan)

    method = "Exact tiered"
    snapshot = []
    cut_plan = pd.DataFrame()
    cut_budget_met = False
    exact = (2 * len(media)) ** len(links) <= EXACT_STATE_LIMIT
    if not exact:
        method = "Greedy estimate"
    if exact or not missing:
        for fraction in sorted({0.0, .05, .10, .15, .20, .25, .30, cut}):
            cap = budget * (1.0 - fraction)
            if exact:
                candidate, fits = select_plan_tiered(options, cap)
            else:
                candidate = select_plan_greedy(options, cap)
                fits = bool(candidate.attrs["budget_met"])
            failed = [] if "valid" not in candidate else candidate.loc[~candidate["valid"], "link_id"].tolist()
            snapshot.append({
                "cut_pct": round(fraction * 100, 10),
                "budget": cap,
                "total_cost": float(candidate["cost"].sum()),
                "budget_met": fits,
                "nonzero_shortfall_links": ", ".join(failed),
                "hard_shortfall_total": float(candidate.filter(items=[
                    "length_shortfall", "rate_shortfall", "power_shortfall", "snr_shortfall"
                ]).sum().sum()),
                "soft_shortfall_total": float(candidate["avail_shortfall"].sum()) if "avail_shortfall" in candidate else 0.0,
            })
            if fraction == cut:
                cut_plan, cut_budget_met = candidate, fits
    technical_checks = [
        ("Link–media options evaluated", len(links) * len(media), len(options)),
        ("Links with a compliant medium", len(links), len(plan)),
        ("Primary link subnets allocated", len(links), len(wan)),
        ("Building LAN subnets allocated", len(buildings), len(lans)),
    ]
    checks = pd.DataFrame([
        {"check": label, "expected": expected, "actual": actual,
         "status": "PASS" if expected == actual else "FAIL"}
        for label, expected, actual in technical_checks
    ])
    tables = {
        "options": costed, "media_plan": plan, "cost_structure": _cost_structure(costed, plan),
        "scenario_checks": checks,
        "rejected": rejection_log(costed), "sensitivity": pd.DataFrame(snapshot),
        "primary_subnets": wan, "building_lans": lans,
    }
    return Scenario(inputs, tables, budget, cut, cut_plan, cut_budget_met, missing, method, addresses,
                    handoff, validated_packet_tracer_lab(handoff))



def scenario_artifacts(scenario: Scenario) -> dict[str, bytes]:
    """Serialize exports shared by the CLI and the dashboard."""
    artifacts = {
        f"{name}.csv": frame.to_csv(index=False).encode("utf-8")
        for name, frame in scenario.tables.items()
    }
    artifacts["scenario_summary.json"] = (json.dumps({
        "budget": scenario.budget,
        "selected_cost": float(scenario.tables["media_plan"]["cost"].sum()),
        "unserved_links": scenario.missing_links,
        "configured_cut": scenario.cut,
        "cut_budget_met": scenario.cut_budget_met if not scenario.cut_plan.empty else None,
        "cut_requirements_met": (
            bool(scenario.cut_plan["valid"].all()) if "valid" in scenario.cut_plan
            else (True if not scenario.cut_plan.empty else None)
        ),
        "sensitivity_method": scenario.method if not scenario.cut_plan.empty else None,
        "packet_tracer_handoff_available": scenario.packet_tracer is not None,
        "packet_tracer_lab_available": scenario.packet_tracer_lab is not None,
    }, indent=2) + "\n").encode("utf-8")
    artifacts["configured_budget_plan.csv"] = scenario.cut_plan.to_csv(index=False).encode("utf-8")
    if scenario.packet_tracer is not None:
        artifacts["address_table.md"] = scenario.addressing.encode("utf-8")
        artifacts["packet_tracer_handoff.zip"] = scenario.packet_tracer
    if scenario.packet_tracer_lab is not None:
        artifacts[PACKET_TRACER_LAB_EXPORT] = scenario.packet_tracer_lab
    return artifacts
