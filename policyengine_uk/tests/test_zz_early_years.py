import numpy as np, pytest
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_uk import Simulation
from policyengine_uk.tests.test_state_pension_computed_export import (
    ADDON,
    BASIC,
    COMPONENTS,
    NEW,
    OVERLAPS,
    computed_frame,
    dictionary_frame,
    native_simulation,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("supplied", COMPONENTS)
@pytest.mark.parametrize("split", [True, False])
def test_early(supplied, split):
    out = []
    for year in range(1988, 2025, 1):
        sim = native_simulation(weighted=False, split=split)
        sim.set_input(supplied, year, [100])
        gov = sim.tax_benefit_system.parameters(str(year)).gov
        try:
            has = f"{int(hasattr(gov.dwp.state_pension.basic_state_pension, 'amount'))}{int(hasattr(gov.economic_assumptions.indices, 'september_cpi_uprating'))}"
        except Exception as e:
            has = type(e).__name__
        row = ""
        for name in (*COMPONENTS, *OVERLAPS):
            try:
                sim.clone().calculate(name, year)
                row += "."
            except Exception as e:
                row += type(e).__name__[0]
        ex = ""
        for f in (computed_frame, dictionary_frame):
            try:
                f(sim)
                ex += "ok "
            except Exception as e:
                ex += f"{type(e).__name__}:{str(e)[:50]} "
        out.append(f"{year} has={has} {row} {ex}")
    pytest.fail("\n".join(out), pytrace=False)
