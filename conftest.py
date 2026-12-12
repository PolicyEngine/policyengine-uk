"""Load the pure source-tree pytest diagnostic without importing the model."""

from importlib import util
from pathlib import Path


def pytest_configure(config):
    try:
        path = (
            Path(__file__).parent / "policyengine_uk" / "tests" / "_ci_numeric_probe.py"
        )
        spec = util.spec_from_file_location("_pe_uk_ci_numeric_probe_helper", path)
        if spec is None or spec.loader is None:
            return
        helper = util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        helper.register(config)
    except Exception:
        # Missing/incompatible diagnostics do not change test outcomes.
        pass
