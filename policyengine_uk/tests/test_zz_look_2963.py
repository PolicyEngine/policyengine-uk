import pytest
from policyengine_uk import Simulation

def test_look():
    rows = []
    for year, pay, interest in [(2016, 43000, 0), (2016, 40000, 15000), (2015, 42385, 0), (2015, 40000, 15000)]:
        for share in [None, 0]:
            p = {"age": {year: 45}, "employment_income": {year: pay}, "savings_interest_income": {year: interest}, "personal_pension_contributions": {year: 20000}, "employer_pension_contributions": {year: 40000}}
            if share is not None:
                p["pension_input_share_before_9_july_2015"] = {year: share}
            s = Simulation(situation={"people": {"a": p}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"], "region": {year: "SCOTLAND"}}}})
            rows.append((year, pay, interest, share, round(float(s.calculate("income_tax", year)[0]), 2), round(float(s.calculate("personal_pension_contributions_tax", year)[0]), 2)))
    pytest.fail("LOOK " + "\nLOOK ".join(map(str, rows)))
