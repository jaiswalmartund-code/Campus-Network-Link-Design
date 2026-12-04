"""Run CampusLink Planner from a folder of scenario CSVs."""

import argparse
from pathlib import Path

from linecode import save_spectrum_plot
from scenario import DEFAULT_DATA, PACKET_TRACER_LAB_EXPORT, PROJECT_ROOT, read_scenario, run_scenario, scenario_artifacts


def run_pipeline(data_dir: Path = DEFAULT_DATA, results_dir: Path = PROJECT_ROOT / "results", *, plots: bool = True):
    """Calculate an entire scenario, then export its artifacts to the selected directory."""
    scenario = run_scenario(read_scenario(data_dir))
    files = scenario_artifacts(scenario)
    results_dir.mkdir(parents=True, exist_ok=True)
    if plots:
        save_spectrum_plot(str(results_dir / "line_code_spectrum.png"))
    for filename, payload in files.items():
        (results_dir / filename).write_bytes(payload)
    for filename in ("address_table.md", "packet_tracer_handoff.zip", PACKET_TRACER_LAB_EXPORT):
        if filename not in files:
            (results_dir / filename).unlink(missing_ok=True)
    plan = scenario.tables["media_plan"]
    print(plan.to_string(index=False))
    print(f"Selected-link cost: {plan['cost'].sum():,.2f} | Budget: {scenario.budget:,.2f}")
    if scenario.missing_links:
        print("No compliant medium for: " + ", ".join(scenario.missing_links))
    return scenario


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--results-dir", type=Path, default=PROJECT_ROOT / "results")
    parser.add_argument("--no-plots", action="store_true", help="Skip the optional Matplotlib spectrum plot.")
    arguments = parser.parse_args()
    try:
        run_pipeline(arguments.data_dir, arguments.results_dir, plots=not arguments.no_plots)
    except (ValueError, OSError, ArithmeticError) as error:
        parser.exit(1, f"{error}\n")
