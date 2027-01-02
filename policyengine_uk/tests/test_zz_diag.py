import traceback
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.utils.supplied_inputs import supplied_rows
from policyengine_uk.utils.state_pension import _birth_date_given, _report_age_given
from policyengine_uk.tests.test_pension_report_year import report_2025
from policyengine_core.periods import period as P

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
CASES = [
    [(1946, [2024, 2026], True), (1946, [2025, 2026], False)],
    [(1946, [2025, 2026], True), (1955, [2024], False)],
    [(1955, [2024, 2026], True), (1944, [2025], False)],
]


def test_diag():
    out = []
    for people in CASES:
        homes = [report_2025(*p) for p in people]
        units = {str(i): {"members": [str(i)]} for i in range(len(homes))}
        s = {"people": {str(i): p for i, (p, _) in enumerate(homes)}, "benunits": units,
             "households": {i: {**h, "region": {2026: "LONDON"}} for i, h in units.items()}}
        t = Simulation(situation={"people": {"one": {"age": {2026: 35}}}})
        sim = t.clone(clone_tax_benefit_system=False)
        sim.build_from_situation(s)
        h = sim.persons.get_holder("date_of_birth")
        out.append(f"known {[(str(p), h.get_array(p).tolist()) for p in h.get_known_periods()]}")
        out.append(f"keys {[str(k) for k in sim._user_input_keys if k[0] in ('date_of_birth','age')]}")
        sim.input_variables = sim.get_known_variables()
        sim.calculated_periods = []
        for y in (2025, 2026):
            out.append(f"{y} rows {supplied_rows(sim.persons,'date_of_birth',P(y)).tolist()} given {_birth_date_given(sim.persons,P(y)).tolist()} age {sim.persons('age',P(y)).tolist()} ragegiven {_report_age_given(sim.persons,P(2026),P(y)).tolist()}")
        for name in ("state_pension", "household_net_income"):
            try:
                out.append(f"{name} {np.asarray(sim.calculate(name, 2026)).tolist()}")
            except ValueError as e:
                fr = [f"{f.filename.split('/')[-1]}:{f.lineno}" for f in traceback.extract_tb(e.__traceback__) if "policyengine_uk/" in f.filename and "simulation.py" not in f.filename]
                out.append(f"{name} STOP {str(e)[-60:]} {fr}")
    raise AssertionError("\n".join("DIAG " + o for o in out))
