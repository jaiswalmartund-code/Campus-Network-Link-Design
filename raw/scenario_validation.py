"""Validation for input tables edited through the optional dashboard."""

import math
from collections.abc import Callable

import pandas as pd


REQUIRED_COLUMNS = {
    "links": (
        "link_id", "bldg_a", "bldg_b", "length_m", "target_mbps",
        "avail_target", "emi_heavy", "has_conduit",
    ),
    "media": (
        "media", "loss_db_per_km", "loss_db_per_100m", "bandwidth_mhz",
        "bandwidth_mhz_km", "carrier_mhz", "signal_levels", "pairs",
        "max_distance_m", "cost_per_m", "install_per_m", "fixed_cost",
        "mtbf_h", "mttr_h", "cable_failure_rate_per_km", "tx_power_dbm",
        "rx_sensitivity_dbm", "source",
    ),
    "params": (
        "budget", "budget_cut", "safety_factor", "noise_figure_db",
        "connector_loss_db", "min_margin_db", "crosstalk_noise_dbm",
        "emi_noise_dbm_normal", "emi_noise_dbm_heavy", "transceiver_mtbf_h",
        "transceiver_mttr_h", "armoured_surcharge_per_m", "source",
    ),
    "buildings": ("building", "lan_hosts_needed", "source"),
}

NUMERIC_COLUMNS = {
    "links": (
        "length_m", "target_mbps", "avail_target",
    ),
    "media": (
        "loss_db_per_km", "loss_db_per_100m", "bandwidth_mhz",
        "bandwidth_mhz_km", "carrier_mhz", "signal_levels", "pairs",
        "max_distance_m", "cost_per_m", "install_per_m", "fixed_cost",
        "mtbf_h", "mttr_h", "cable_failure_rate_per_km", "tx_power_dbm",
        "rx_sensitivity_dbm",
    ),
    "params": (
        "budget", "budget_cut", "safety_factor", "noise_figure_db",
        "connector_loss_db", "min_margin_db", "crosstalk_noise_dbm",
        "emi_noise_dbm_normal", "emi_noise_dbm_heavy", "transceiver_mtbf_h",
        "transceiver_mttr_h", "armoured_surcharge_per_m",
    ),
    "buildings": ("lan_hosts_needed",),
}

BOOLEAN_VALUES = {"true", "yes", "y", "1", "false", "no", "n", "0"}


def _is_blank(value: object) -> bool:
    """Return whether a scalar is missing or contains only whitespace."""
    return bool(pd.isna(value)) or (isinstance(value, str) and not value.strip())


def validate_inputs(
    links: pd.DataFrame,
    media: pd.DataFrame,
    params: pd.DataFrame,
    buildings: pd.DataFrame,
) -> list[str]:
    """Return validation problems for the four input tables without modifying them."""
    frames = {
        "links": links,
        "media": media,
        "params": params,
        "buildings": buildings,
    }
    problems: list[str] = []
    numeric_values: dict[tuple[str, str], pd.Series] = {}

    for name, frame in frames.items():
        missing_columns = [
            column for column in REQUIRED_COLUMNS[name] if column not in frame.columns
        ]
        if missing_columns:
            problems.append(
                f"{name}: missing required columns: {', '.join(missing_columns)}"
            )
        if frame.empty:
            problems.append(f"{name}: must contain at least one data row")

        for column in REQUIRED_COLUMNS[name]:
            if column not in frame.columns:
                continue
            for row_index, value in frame[column].items():
                if _is_blank(value):
                    problems.append(
                        f"{name}: blank value in required column {column}, "
                        f"row {row_index + 2}"
                    )

        for column in NUMERIC_COLUMNS[name]:
            if column not in frame.columns:
                continue
            converted = pd.to_numeric(frame[column], errors="coerce")
            numeric_values[(name, column)] = converted
            for row_index, value in converted.items():
                if pd.isna(value) or not math.isfinite(float(value)):
                    problems.append(
                        f"{name}: {column} must contain finite numeric values "
                        f"(row {row_index + 2})"
                    )

    if len(params) != 1:
        problems.append("params: must contain exactly one data row")

    for column in ("emi_heavy", "has_conduit"):
        if column in links.columns:
            for row_index, value in links[column].items():
                if not isinstance(value, bool) and str(value).strip().lower() not in BOOLEAN_VALUES:
                    problems.append(
                        f"links: invalid boolean {value!r} in {column}, "
                        f"row {row_index + 2}"
                    )

    if "link_id" in links.columns:
        duplicated = links["link_id"].astype(str).duplicated(keep=False)
        if duplicated.any():
            values = sorted(links.loc[duplicated, "link_id"].astype(str).unique())
            problems.append(f"links: link_id values must be unique; duplicates: {', '.join(values)}")

    for frame, column in ((media, "media"), (buildings, "building")):
        if column in frame and frame[column].astype(str).str.strip().duplicated().any():
            problems.append(f"{column}: identifiers must be unique")
    if "media" in media:
        unsupported = set(media["media"].dropna().astype(str)) - {"cat6", "om3", "smf", "radio"}
        if unsupported:
            problems.append(f"media: unsupported identifiers: {', '.join(sorted(unsupported))}")
    if {"bldg_a", "bldg_b"} <= set(links) and links["bldg_a"].eq(links["bldg_b"]).any():
        problems.append("links: endpoints must be different buildings")

    if "building" in buildings.columns:
        known_buildings = set(buildings["building"].dropna().astype(str))
        for column in ("bldg_a", "bldg_b"):
            if column not in links.columns:
                continue
            for row_index, value in links[column].items():
                if not _is_blank(value) and str(value) not in known_buildings:
                    problems.append(
                        f"links: {column} value {value!r} does not match a building "
                        f"(row {row_index + 2})"
                    )

    def check_range(
        table: str,
        column: str,
        predicate: Callable[[float], bool],
        requirement: str,
    ) -> None:
        values = numeric_values.get((table, column))
        if values is None:
            return
        for row_index, value in values.items():
            if pd.isna(value) or not math.isfinite(float(value)):
                continue
            if not predicate(float(value)):
                problems.append(
                    f"{table}: {column} must {requirement} (row {row_index + 2})"
                )

    check_range("links", "length_m", lambda value: value > 0, "be greater than 0")
    check_range("links", "target_mbps", lambda value: value > 0, "be greater than 0")
    check_range(
        "links", "avail_target", lambda value: 0 < value <= 1, "be greater than 0 and at most 1"
    )
    for column in ("cost_per_m", "install_per_m", "fixed_cost"):
        check_range("media", column, lambda value: value >= 0, "be at least 0")
    for column in ("mtbf_h", "mttr_h", "max_distance_m"):
        check_range("media", column, lambda value: value > 0, "be greater than 0")
    check_range("params", "budget", lambda value: value > 0, "be greater than 0")
    check_range("params", "budget_cut", lambda value: 0 <= value < 1, "be at least 0 and less than 1")
    check_range("params", "safety_factor", lambda value: value > 0, "be greater than 0")
    check_range("buildings", "lan_hosts_needed", lambda value: value > 0, "be greater than 0")

    check_range("buildings", "lan_hosts_needed", lambda value: value.is_integer(), "be a whole number")
    check_range("media", "pairs", lambda value: value >= 1 and value.is_integer(), "be a positive integer")
    check_range("media", "signal_levels", lambda value: value >= 2 and value.is_integer(), "be an integer of at least 2")
    check_range("media", "cable_failure_rate_per_km", lambda value: value > 0, "be greater than 0")
    for column in ("loss_db_per_km", "loss_db_per_100m"):
        check_range("media", column, lambda value: value >= 0, "be at least 0")
    for column in ("connector_loss_db", "min_margin_db", "armoured_surcharge_per_m"):
        check_range("params", column, lambda value: value >= 0, "be at least 0")
    for column in ("transceiver_mtbf_h", "transceiver_mttr_h"):
        check_range("params", column, lambda value: value > 0, "be greater than 0")
    if "media" in media:
        for index, name in media["media"].items():
            fields = {"cat6": ("bandwidth_mhz",), "radio": ("bandwidth_mhz", "carrier_mhz"),
                      "om3": ("bandwidth_mhz_km",), "smf": ("bandwidth_mhz_km",)}.get(str(name), ())
            for field in fields:
                values = numeric_values.get(("media", field))
                if values is not None and pd.notna(values.loc[index]) and values.loc[index] <= 0:
                    problems.append(f"media: {field} must be greater than 0 for {name} (row {index + 2})")

    return problems
