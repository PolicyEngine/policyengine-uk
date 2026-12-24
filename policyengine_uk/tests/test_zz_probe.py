import copy, pickle
import numpy as np, pytest
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.tests.test_school_travel_saved_inputs import FACTS, PREFIX, STATUS, _children, _status, _text, _dataset

D = PREFIX + "assessment_date"

def test_p():
    out = []
    def add(n, f):
        try: out.append(f"{n} => {f()}")
        except Exception as e: out.append(f"{n} => {type(e).__name__}: {str(e)[:200]}")
    s = _children(FACTS, {})
    h = s.get_holder(D).get_array("2026")
    add("holder type", lambda: (type(h).__name__, h.dtype, h))
    add("calc type", lambda: type(np.asarray(s.calculate(D, 2026))).__name__)
    add("default type", lambda: type(s.get_holder(D).default_array()).__name__)
    add("status", lambda: _status(s, 2026))
    add("deepcopy", lambda: _status(copy.deepcopy(s), 2026))
    add("clone", lambda: _status(s.clone(), 2026))
    add("branch", lambda: _status(s.get_branch("b"), 2026))
    add("pickle", lambda: type(pickle.loads(pickle.dumps(h))).__name__)
    add("df", lambda: s.calculate_dataframe([D, STATUS], 2026).to_dict("list"))
    def reset():
        s.set_input(D, 2026, [None, "2026-06-15"]); a = _status(s, 2026)
        s.set_input(D, 2026, ["2026-06-15", None]); return a, _status(s, 2026)
    add("reset", reset)
    def ax(**k):
        p = {"c": {PREFIX + n: {2026: _text(v)} for n, v in FACTS.items()}, "p": {"age": {2026: 40}}}
        return Simulation(situation={"people": p, "benunits": {"b": {"members": ["c", "p"]}}, "households": {"h": {"members": ["c", "p"], "region": {2026: k.pop("region")}}}, "axes": [[{"period": 2026} | k]]})
    for r in ("LONDON", "SCOTLAND"):
        add("axis income " + r, lambda: _status(ax(region=r, name="employment_income", min=0, max=50000, count=3, index=1), 2026))
    add("axis walk", lambda: _status(ax(region="LONDON", name=PREFIX + "walking_distance", min=0, max=4, count=5), 2026))
    add("axis road", lambda: _status(ax(region="LONDON", name=PREFIX + "road_distance", min=5, max=7, count=3), 2026))
    add("axis count", lambda: _status(ax(region="LONDON", name=PREFIX + "nearer_suitable_school_count", min=0, max=3, count=7), 2026))
    add("axis other person's date", lambda: _status(ax(region="LONDON", name=D, min=20619, max=20620, count=2, index=1), 2026))
    add("ds no travel columns", lambda: _status(Microsimulation(dataset=_dataset(2026)), 2026))
    add("income tax same", lambda: [float(Simulation(situation={"people": {"p": {"age": {2026: 40}, "employment_income": {2026: 40000}}}}).calculate("household_net_income", 2026)[0])])
    pytest.fail("\n".join(o.replace("\n", " ") for o in out), pytrace=False)
