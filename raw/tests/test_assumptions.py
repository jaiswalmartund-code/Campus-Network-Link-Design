from pathlib import Path

import pandas as pd


ROOT = Path(__file__).parents[2]


def test_baseline_availability_inputs_match_documented_planning_assumptions() -> None:
    """Keep the planning basis traceable without treating estimates as measured data."""
    media = pd.read_csv(ROOT / "data" / "media.csv")
    params = pd.read_csv(ROOT / "data" / "params.csv").iloc[0]
    reference = "Availability: planning assumptions in document/assumptions.md#availability-inputs."
    assert all(reference in source for source in [*media["source"], params["source"]])

    documented = {}
    assumptions = (ROOT / "document" / "assumptions.md").read_text(encoding="utf-8")
    for line in assumptions.splitlines():
        if line.startswith("| `"):
            component, field, value, _ = (cell.strip(" `") for cell in line.strip("|").split("|"))
            documented[component, field] = float(value)

    actual = {
        (row.media, field): getattr(row, field)
        for row in media.itertuples(index=False)
        for field in ("cable_failure_rate_per_km", "mttr_h")
    }
    actual.update({("transceiver", field): params[field] for field in ("transceiver_mtbf_h", "transceiver_mttr_h")})
    assert actual == documented
