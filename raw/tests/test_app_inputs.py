import pandas as pd
import pytest

from raw.app.inputs_validation import REQUIRED_COLUMNS, validate_inputs


@pytest.fixture
def valid_inputs():
    links = pd.DataFrame([{
        "link_id": "L1",
        "bldg_a": "Bldg-A",
        "bldg_b": "Bldg-B",
        "length_m": 40,
        "target_mbps": 1000,
        "avail_target": 0.999,
        "emi_heavy": "false",
        "has_conduit": "true",
    }])
    media = pd.DataFrame([{
        "media": "smf",
        "loss_db_per_km": 0.35,
        "loss_db_per_100m": 0,
        "bandwidth_mhz": 0,
        "bandwidth_mhz_km": 100000,
        "carrier_mhz": 0,
        "signal_levels": 2,
        "pairs": 1,
        "max_distance_m": 10000,
        "cost_per_m": 8,
        "install_per_m": 5,
        "fixed_cost": 1200,
        "mtbf_h": 1000000,
        "mttr_h": 12,
        "cable_failure_rate_per_km": 0.00001,
        "tx_power_dbm": -9,
        "rx_sensitivity_dbm": -20,
        "source": "Datasheet source to confirm",
    }])
    params = pd.DataFrame([{
        "budget": 97000,
        "budget_cut": 0.15,
        "safety_factor": 1.5,
        "noise_figure_db": 6,
        "connector_loss_db": 1,
        "min_margin_db": 3,
        "crosstalk_noise_dbm": -80,
        "emi_noise_dbm_normal": -90,
        "emi_noise_dbm_heavy": -45,
        "transceiver_mtbf_h": 500000,
        "transceiver_mttr_h": 4,
        "armoured_surcharge_per_m": 1.5,
        "source": "Model assumptions source",
    }])
    buildings = pd.DataFrame([
        {"building": "Bldg-A", "lan_hosts_needed": 50, "source": "Host count assumption"},
        {"building": "Bldg-B", "lan_hosts_needed": 50, "source": "Host count assumption"},
    ])
    return links, media, params, buildings


def test_valid_inputs_have_no_problems(valid_inputs):
    assert validate_inputs(*valid_inputs) == []


@pytest.mark.parametrize(
    ("table_index", "column"),
    [
        (table_index, column)
        for table_index, table_name in enumerate(("links", "media", "params", "buildings"))
        for column in REQUIRED_COLUMNS[table_name]
    ],
)
def test_blank_required_cells_are_reported(valid_inputs, table_index, column):
    frames = [frame.copy() for frame in valid_inputs]
    frames[table_index][column] = frames[table_index][column].astype(object)
    frames[table_index].loc[0, column] = "   "
    assert any(column in problem and "blank" in problem for problem in validate_inputs(*frames))


@pytest.mark.parametrize(
    ("table_index", "column", "value"),
    [
        (0, "link_id", ""),
        (0, "bldg_a", ""),
        (0, "bldg_b", ""),
        (0, "length_m", 0),
        (0, "target_mbps", 0),
        (0, "avail_target", 0),
        (0, "emi_heavy", "maybe"),
        (0, "has_conduit", "maybe"),
        (1, "media", ""),
        (1, "loss_db_per_km", ""),
        (1, "loss_db_per_100m", ""),
        (1, "bandwidth_mhz", ""),
        (1, "bandwidth_mhz_km", ""),
        (1, "carrier_mhz", ""),
        (1, "signal_levels", ""),
        (1, "pairs", ""),
        (1, "max_distance_m", 0),
        (1, "cost_per_m", -1),
        (1, "install_per_m", -1),
        (1, "fixed_cost", -1),
        (1, "mtbf_h", 0),
        (1, "mttr_h", 0),
        (1, "cable_failure_rate_per_km", ""),
        (1, "tx_power_dbm", ""),
        (1, "rx_sensitivity_dbm", ""),
        (1, "source", ""),
        (2, "budget", 0),
        (2, "budget_cut", 1),
        (2, "safety_factor", 0),
        (2, "noise_figure_db", ""),
        (2, "connector_loss_db", ""),
        (2, "min_margin_db", ""),
        (2, "crosstalk_noise_dbm", ""),
        (2, "emi_noise_dbm_normal", ""),
        (2, "emi_noise_dbm_heavy", ""),
        (2, "transceiver_mtbf_h", ""),
        (2, "transceiver_mttr_h", ""),
        (2, "armoured_surcharge_per_m", ""),
        (2, "source", ""),
        (3, "building", ""),
        (3, "lan_hosts_needed", 0),
        (3, "source", ""),
    ],
)
def test_invalid_required_value_is_reported(valid_inputs, table_index, column, value):
    frames = [frame.copy() for frame in valid_inputs]
    frames[table_index][column] = frames[table_index][column].astype(object)
    frames[table_index].loc[0, column] = value
    problems = validate_inputs(*frames)
    assert problems
    assert any(column in problem for problem in problems)


@pytest.mark.parametrize(
    ("table_index", "column", "value"),
    [
        (0, "length_m", "not a number"),
        (1, "loss_db_per_km", "not a number"),
        (2, "budget", "not a number"),
        (3, "lan_hosts_needed", "not a number"),
    ],
)
def test_nonnumeric_values_are_reported(valid_inputs, table_index, column, value):
    frames = [frame.copy() for frame in valid_inputs]
    frames[table_index][column] = frames[table_index][column].astype(object)
    frames[table_index].loc[0, column] = value
    assert any(column in problem for problem in validate_inputs(*frames))


@pytest.mark.parametrize(
    ("column", "value"),
    [("length_m", -1), ("target_mbps", -1), ("avail_target", 1.1)],
)
def test_link_constraints(valid_inputs, column, value):
    links, media, params, buildings = [frame.copy() for frame in valid_inputs]
    links.loc[0, column] = value
    assert any(column in problem for problem in validate_inputs(links, media, params, buildings))


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("cost_per_m", -1), ("install_per_m", -1), ("fixed_cost", -1),
        ("mtbf_h", 0), ("mttr_h", 0), ("max_distance_m", 0),
    ],
)
def test_media_constraints(valid_inputs, column, value):
    links, media, params, buildings = [frame.copy() for frame in valid_inputs]
    media.loc[0, column] = value
    assert any(column in problem for problem in validate_inputs(links, media, params, buildings))


@pytest.mark.parametrize(
    ("column", "value"),
    [("budget", 0), ("budget_cut", -0.1), ("budget_cut", 1), ("safety_factor", 0)],
)
def test_parameter_constraints(valid_inputs, column, value):
    links, media, params, buildings = [frame.copy() for frame in valid_inputs]
    params.loc[0, column] = value
    assert any(column in problem for problem in validate_inputs(links, media, params, buildings))


def test_link_ids_must_be_unique(valid_inputs):
    links, media, params, buildings = [frame.copy() for frame in valid_inputs]
    links.loc[1] = links.loc[0]
    assert any("link_id" in problem for problem in validate_inputs(links, media, params, buildings))


@pytest.mark.parametrize("column", ["bldg_a", "bldg_b"])
def test_link_buildings_must_exist(valid_inputs, column):
    links, media, params, buildings = [frame.copy() for frame in valid_inputs]
    links.loc[0, column] = "Unknown"
    assert any(column in problem for problem in validate_inputs(links, media, params, buildings))


def test_blank_media_source_is_rejected(valid_inputs):
    links, media, params, buildings = [frame.copy() for frame in valid_inputs]
    media.loc[0, "source"] = "   "
    assert any("source" in problem for problem in validate_inputs(links, media, params, buildings))
