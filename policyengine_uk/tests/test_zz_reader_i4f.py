import pytest
from policyengine_uk import Simulation
def test_group():
    L = []; P = "statutory_paternity_pay"
    F = {P + "_average_weekly_earnings": {2026: 500.0}, P + "_continuous_employment": {2026: True}, P + "_qualifying_year": {2026: 2026}, P + "_paid_weeks": {2026: 2.0}}
    for w, couple in ((11700.0, 0), (19000.0, 1)):
        for tag, x in (("facts", F), ("cash", {P: {2026: 388.64}}), ("none", {})):
            pp = {"f": {"age": {2026: 32}, "employment_income": {2026: w}, **x}, "k": {"age": {2026: 5}}}
            if couple: pp["m"] = {"age": {2026: 31}}
            s = Simulation(situation=dict(people=pp, benunits={"b": {"members": list(pp), "would_claim_uc": {2026: True}}}, households={"h": {"members": list(pp), "region": {2026: "LONDON"}, "rent": {2026: 9000.0}, "tenure_type": {2026: "RENT_PRIVATELY"}}}))
            z = lambda v: s.calculate(v, 2026)
            L.append(f"wage {w} couple{couple} {tag}: gross {z('uc_gross_employed_earnings')} group {z('uc_work_related_group').decode_to_str()} UC {z('universal_credit')} net {z('household_net_income')}")
    pytest.fail("\n" + "\n".join(L), pytrace=False)
