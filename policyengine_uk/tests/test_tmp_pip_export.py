import warnings

import numpy as np
import pandas as pd

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.utils import supplied_inputs


def test_export(monkeypatch):
    ids = np.arange(2)
    data = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": 40,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=2025,
    )
    out = []
    for name, first, second in (
        ("pip_dl_communicating_verbally", ["E", "NOT_GIVEN"], ["NOT_GIVEN", "D"]),
        ("pip_dl_activity_points", [12, -1], [-1, 8]),
    ):
        for registered in (True, False):
            with monkeypatch.context() as m:
                if not registered:
                    m.setattr(supplied_inputs, "READS_EARLIER_INPUTS", frozenset())
                s = Microsimulation(dataset=data)
                s.set_input(name, 2025, np.array(first))
                s.set_input(name, 2026, np.array(second))
                before = np.asarray(s.calculate("pip_dl", 2026)).tolist()
                with warnings.catch_warnings(record=True) as w:
                    warnings.simplefilter("always")
                    d = UKSingleYearDataset.from_simulation(s, 2026)
                named = [str(x.message) for x in w if name in str(x.message)]
                after = np.asarray(
                    Microsimulation(dataset=d).calculate("pip_dl", 2026)
                ).tolist()
                out.append((name, registered, before, after, len(named)))
    raise AssertionError("LOOK " + repr(out))
