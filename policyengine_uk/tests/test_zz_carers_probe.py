from policyengine_uk import Simulation
from policyengine_uk.tests.test_uc_carer_element_order import SAME_PERSON, family, in_every_order, HOLDER


def test_probe():
    out = []
    v = ["carers_allowance", HOLDER, "uc_carer_element", "universal_credit", "household_net_income"]
    for reported in (None, 4_495.40, 1):
        worker = {"employment_income_before_lsr": 5_000}
        if reported:
            worker["carers_allowance_reported"] = reported
        people = family(worker, {"uc_is_ineligible_partner": True}, would_claim_carers_allowance=True)
        for r in in_every_order(people, v, family=SAME_PERSON):
            out.append(("single", reported, r["carers_allowance"], r["uc_carer_element"], r["universal_credit"], r["household_net_income"]))
    carer = {"care_hours": 35, "would_claim_carers_allowance": True}
    for elder, younger in ((5_200, 0), (0, 0), (0, 5_200)):
        people = {"a": {**carer, "age": 71, "state_pension": elder}, "b": {**carer, "age": 70, "state_pension": younger}}
        for r in in_every_order(people, ["carers_allowance", "household_net_income"], 2030, family=SAME_PERSON):
            out.append(("pensioners 2030", elder, younger, r["carers_allowance"], r["household_net_income"]))
    raise AssertionError("\n" + "\n".join(map(str, out)))
