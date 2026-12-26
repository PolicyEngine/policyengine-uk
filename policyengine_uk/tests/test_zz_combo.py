import itertools
from policyengine_uk import Simulation

Y = 2024
CASES = [
    (rent, beds, pay, part, flag)
    for rent, beds, pay, part in itertools.product(
        (9_600, 12_480, 15_600, 18_720, 24_000), (0, 1, 2, 3), (0, 7_000, 10_000, 14_000, 20_000), ("pip_m_category", "pip_dl_category")
    )
    for flag in (False, True)
]


def test_print():
    out = []
    people, units, homes = {}, {}, {}
    for i, (rent, beds, pay, part, flag) in enumerate(CASES):
        p = dict(age=41, employment_income=pay, hours_worked=832, working_tax_credit_reported=1, housing_benefit_reported=1, is_disabled_for_benefits=flag)
        p["pip_m_category"] = "STANDARD" if part == "pip_m_category" else "NONE"
        p["pip_dl_category"] = "STANDARD" if part == "pip_dl_category" else "NONE"
        people[f"w{i}"] = {k: {Y: v} for k, v in p.items()}
        units[f"f{i}"] = {"members": [f"w{i}"], "would_claim_uc": {Y: False}, "would_claim_uc_at_legacy_closure": {Y: False}}
        homes[f"h{i}"] = {"members": [f"w{i}"], "region": {Y: "LONDON"}, "tenure_type": {Y: "RENT_FROM_COUNCIL"}, "rent": {Y: rent}, "num_bedrooms": {Y: beds}}
    sim = Simulation(situation={"people": people, "benunits": units, "households": homes})
    w = sim.calculate("working_tax_credit", Y)
    h = sim.calculate("housing_benefit", Y)
    n = sim.calculate("household_net_income", Y)
    for i, c in enumerate(CASES):
        out.append("ZZ|%s|%s|%s|%s|%d|%.2f|%.2f|%.2f" % (*c[:3], c[3][4:6], c[4], float(w[i]), float(h[i]), float(n[i])))
    raise AssertionError("\n" + "\n".join(" ~ ".join(out[i : i + 10]) for i in range(0, len(out), 10)))
