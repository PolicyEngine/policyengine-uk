import inspect
import numpy as np, pandas as pd
from policyengine_core.enums import EnumArray
from policyengine_core.data import Dataset
from policyengine_uk import Microsimulation, Simulation, Scenario
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.tests.test_school_travel_saved_inputs import _dataset, _status, FACTS, PREFIX, _text

CLOSE = FACTS | {"walking_distance": 1.5, "nearer_school_arrangements": "NO", "financial_basis": "NEITHER_TARGETED_FSM_NOR_CURRENT_MAX_WTC"}


def sit(f):
    p = {"a": {PREFIX + k: {2026: _text(v)} for k, v in f.items()}}
    return {"people": p, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}


def test_probe(tmp_path):
    out = []

    def do(name, f):
        try:
            out.append((name, f()))
        except Exception as e:
            out.append((name, "ERR " + type(e).__name__ + " " + str(e)[:250]))

    out.append(inspect.getsource(EnumArray.decode_to_str))
    M = PREFIX + "mobility_assessment"
    base = Simulation(situation=sit(CLOSE))
    do("base", lambda: _status(base, 2026))
    for pos in (-1, 65536, 99):
        s = Simulation(situation=sit(CLOSE))
        s.set_input(M, 2026, np.array([pos]))
        do(f"set {pos}", lambda: _status(s, 2026))
        do(f"clone {pos}", lambda: _status(s.clone(), 2026))
        do(f"frame {pos}", lambda: str(s.to_input_dataframe()[[c for c in s.to_input_dataframe().columns if "mobility_ass" in c]].iloc[0].to_dict()))
        do(f"frame reload {pos}", lambda: _status(Microsimulation(dataset=s.to_input_dataframe()), 2026))
        do(f"from_simulation {pos}", lambda: _status(Microsimulation(dataset=UKSingleYearDataset.from_simulation(s, fiscal_year=2026)), 2026))
        do(f"calc {pos}", lambda: str(s.calculate(M, 2026)))

        class Old(Dataset):
            name = "old"; label = "old"; file_path = tmp_path / f"old{pos}.h5"; data_format = Dataset.TIME_PERIOD_ARRAYS; time_period = 2026
        d = _dataset(2026, **CLOSE)
        arrays = {}
        for t in d.tables:
            for c in t.columns:
                v = t[c].to_numpy()
                if v.dtype == object or v.dtype.kind in "UT":
                    v = v.astype("S")
                if v.dtype.kind == "M":
                    v = v.astype("datetime64[D]").astype("S")
                arrays[c] = {"2026": v}
        arrays[M] = {"2026": np.array([pos])}

        def old():
            o = Old(); o.save_dataset(arrays)
            return _status(Microsimulation(dataset=str(Old.file_path)), 2026)
        do(f"legacy {pos}", old)
        arrays[M] = {"2026": np.array([3])}
        do("legacy 3", old)
        def frame():
            p = d.person.copy()
            f = s.to_input_dataframe().copy()
            c = [x for x in f.columns if "mobility_ass" in x][0]
            f[c] = pos
            return _status(Microsimulation(dataset=f), 2026)
        do(f"frame int {pos}", frame)
    raise AssertionError("\nE   ".join(["PROBE"] + [str(o) for o in out]))
