import pandas as pd
from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import apply_uprating
S = "jsa_contrib_use_assessed_award"
R = "jsa_contrib_reported"
W = "jsa_contrib_assessed_payable_weeks"


def ds(year, n=1, **cols):
    ids = list(range(1, n + 1))
    return UKSingleYearDataset(
        person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 45, **cols}),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame({"household_id": ids, "household_weight": 1.0, "region": "LONDON", "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0}),
        fiscal_year=year,
    )


def test_probe():
    out = []
    reports = [100.0 * k + 0.37 * k for k in range(1, 51)]
    a = Simulation(dataset=ds(2025, 50, **{R: reports, S: False}))
    b = Simulation(dataset=ds(2025, 50, **{R: reports}))
    for y in (2026, 2027, 2030):
        d = a.calculate("jsa_contrib", y).values if hasattr(a.calculate("jsa_contrib", y), "values") else a.calculate("jsa_contrib", y)
        e = b.calculate("jsa_contrib", y)
        out.append((y, "largest gap", float(max(abs(d - e))), float(max(reports))))
    one = Simulation(dataset=ds(2025, 1, **{R: [600.0], S: False}))
    out.append(("sim 2027", one.calculate("jsa_contrib", 2027).item()))
    out.append(("dataset[2027]", Simulation(dataset=one.dataset[2027]).calculate("jsa_contrib", 2027).item()))
    out.append(("export 2027", Simulation(dataset=UKSingleYearDataset.from_simulation(one, 2027)).calculate("jsa_contrib", 2027).item()))
    facts = {S: True, "jsa_contrib_assessed_conditions_met": True, "would_claim_jsa_contrib": True}
    w = Simulation(dataset=ds(2025, 1, **facts, **{W: [26]}))
    for y in (2025, 2026, 2027):
        x = Simulation(dataset=UKSingleYearDataset.from_simulation(w, y))
        out.append(("weeks", y, round(w.calculate("jsa_contrib", y).item(), 2), "export", round(x.calculate("jsa_contrib", y).item(), 2)))
    f = w.to_input_dataframe()
    out.append(("frame", [c for c in f.columns if "jsa" in c]))
    out.append(("frame sim", [round(Simulation(dataset=f).calculate("jsa_contrib", y).item(), 2) for y in (2025, 2026, 2027)]))
    m = UKMultiYearDataset(datasets=[ds(2025, 1, **facts, **{W: [10]}), ds(2026, 1, **facts, **{W: [10]})])
    m[2025].person["age"] = 24
    m[2026].person["age"] = 24
    m.reset_uprating()
    m = apply_uprating(m, parameters)
    m[2026].person["age"] = 26
    out.append(("corrected age", round(Simulation(dataset=m).calculate("jsa_contrib", 2026).item(), 2)))
    t = UKMultiYearDataset(datasets=[ds(2025, 1, **facts, **{W: [13]}), ds(2026, 1, **facts, **{W: [10]})])
    t[2025].person["age"] = 24
    t[2026].person["age"] = 25
    t.reset_uprating()
    out.append(("turning 25", round(Simulation(dataset=apply_uprating(t, parameters)).calculate("jsa_contrib", 2026).item(), 2)))
    assert not out, "\n".join("E " + str(o) for o in out)
