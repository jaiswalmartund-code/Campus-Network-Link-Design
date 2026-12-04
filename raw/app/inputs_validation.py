"""Compatibility import for the dashboard input validator."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenario_validation import REQUIRED_COLUMNS, validate_inputs

__all__ = ["REQUIRED_COLUMNS", "validate_inputs"]
