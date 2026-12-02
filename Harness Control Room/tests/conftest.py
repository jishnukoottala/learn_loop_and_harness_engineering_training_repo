"""Shared deterministic isolation for backend tests."""
import pytest

from app import clock, faults
from app.config import reset_config
from app.world import reset_world


@pytest.fixture(autouse=True)
def isolated_state():
    """Reset global synthetic state and use virtual time."""
    reset_config()
    reset_world()
    faults.clear_faults()
    clock.set_instant(True)
    yield
    faults.clear_faults()
    clock.set_instant(False)
