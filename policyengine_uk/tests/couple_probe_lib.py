"""Made-up families only. Not for merging."""
import importlib.util
from pathlib import Path

from policyengine_uk import Simulation

HERE = Path(__file__).parent / "couple_probe"
GOV = Path(__file__).parents[1] / "variables/gov"
NAMES = {p.stem for d in ("main", "before", "alt", "alt2") for p in (HERE / d).glob("*.py")}


def load(path, tag):
    spec = importlib.util.spec_from_file_location(f"probe_{tag}_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, path.stem)


CLASSES = {
    d: {p.stem: load(p, d) for p in sorted((HERE / d).glob("*.py"))}
    for d in ("main", "before", "alt", "alt2")
}
CLASSES["now"] = {}
for name in NAMES:
    (path,) = GOV.rglob(f"{name}.py")
    CLASSES["now"][name] = load(path, "now")


def simulate(situation, version):
    simulation = Simulation(situation=situation)
    for name, cls in CLASSES[version].items():
        simulation.tax_benefit_system.variables[name] = cls()
    return simulation
