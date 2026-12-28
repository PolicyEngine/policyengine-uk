"""Throwaway: ways of using a simulation, printed to see whether any of them stops. Not for merging."""
import copy

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

Y = 2026
SITE = "has_qualifying_site_or_mooring_liability"
OUT = ("housing_benefit", "uc_housing_costs_element", "council_tax_benefit", "hbai_household_net_income", "benunit_rent", "household_net_income_ahc")


def base(year=Y, tenure="RENT_FROM_COUNCIL", rent=5_200, **bu):
    v = lambda x: {year: x}
    return {
        "people": {
            "a": {"age": v(42), "is_household_head": v(True)},
            "b": {"age": v(74), "state_pension": v(0)},
            "c": {"age": v(30), "employment_income": v(15_000)},
        },
        "benunits": {
            "f": {"members": ["a"], "would_claim_uc": v(True), **{k: v(x[0]) for k, x in bu.items() if x[0] is not None}},
            "g": {"members": ["b"], "would_claim_housing_benefit": v(True), **{k: v(x[1]) for k, x in bu.items() if x[1] is not None}},
            "h": {"members": ["c"], "would_claim_uc": v(False), **{k: v(x[2]) for k, x in bu.items() if x[2] is not None}},
        },
        "households": {"x": {"members": ["a", "b", "c"], "tenure_type": v(tenure), "rent": v(rent), "region": v("LONDON"),
                             "brma": v("INNER_SOUTH_EAST_LONDON"), "council_tax": v(1_500)}},
    }


def test_print():
    known = CountryTaxBenefitSystem().variables
    lines = []

    def show(name, make, year=Y):
        try:
            sim = make()
            got = []
            for v in OUT:
                if v in known:
                    got.append([round(float(x), 2) for x in np.asarray(sim.calculate(v, year)).ravel()[:9]])
        except Exception as e:
            got = f"STOPS {type(e).__name__}: {str(e)[:120]}"
        lines.append(f"QQ {name}: {got}")

    tenures = ("RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT")
    for t in tenures:
        show(f"{t} plain", lambda: Simulation(situation=base(tenure=t)))
        show(f"{t} all True", lambda: Simulation(situation=base(tenure=t, benunit_is_rent_liable=(True, True, True))))
        show(f"{t} all False", lambda: Simulation(situation=base(tenure=t, benunit_is_rent_liable=(False, False, False))))
        s = base(tenure=t)
        s["axes"] = [[{"name": "rent", "count": 3, "min": 0, "max": 9_000, "period": Y}]]
        show(f"{t} axes on rent", lambda: Simulation(situation=s))
        s2 = base(tenure=t, benunit_rent=(5_200, 0, 0))
        s2["axes"] = [[{"name": "benunit_rent", "count": 3, "min": 0, "max": 9_000, "period": Y}]]
        show(f"{t} axes on family rent", lambda: Simulation(situation=s2))
        show(f"{t} clone", lambda: Simulation(situation=base(tenure=t)).clone())
        show(f"{t} branch", lambda: Simulation(situation=base(tenure=t)).get_branch("one"))
        show(f"{t} rent change", lambda: Simulation(situation=base(tenure=t), reform={"gov.contrib.policyengine.economy.rent": {str(Y): 0.1}}))
        show(f"{t} rent falls by all", lambda: Simulation(situation=base(tenure=t), reform={"gov.contrib.policyengine.economy.rent": {str(Y): -1}}))
        for off in ("benunit_rent", "personal_rent", "housing_benefit", "uc_housing_costs_element", "benunit_is_rent_liable"):
            show(f"{t} abolish {off}", lambda: Simulation(situation=base(tenure=t), reform={f"gov.abolitions.{off}": {str(Y): True}}))
        def later():
            sim = Simulation(situation=base(tenure=t))
            sim.calculate("housing_benefit", Y)
            sim.set_input("benunit_is_rent_liable", Y + 1, np.array([True, True, False]))
            return sim
        show(f"{t} input set for the next year", later)
        show(f"{t} next year from it", later, Y + 1)
        for y in (2013, 2014, 2015, 2024, 2030, 2035):
            show(f"{t} {y}", lambda: Simulation(situation=base(y, tenure=t)), y)
        s3 = base(tenure=t)
        s3["benunits"]["f"]["benunit_is_rent_liable"] = {"2025": True, "2027": True}
        show(f"{t} entered for other years", lambda: Simulation(situation=s3))
        s4 = base(tenure=t)
        s4["households"]["x"].pop("rent")
        show(f"{t} no rent", lambda: Simulation(situation=s4))
        s5 = base(tenure=t)
        s5["households"]["x"].pop("tenure_type")
        show(f"{t} no tenure", lambda: Simulation(situation=s5))
        if SITE in known:
            show(f"{t} site", lambda: Simulation(situation=base(tenure=t, **{SITE: (True, True, None)})))
            s6 = base(tenure=t, **{SITE: (True, True, None)})
            s6["axes"] = [[{"name": "rent", "count": 3, "min": 0, "max": 9_000, "period": Y}]]
            show(f"{t} site axes", lambda: Simulation(situation=s6))
            s7 = copy.deepcopy(base(tenure=t))
            s7["benunits"]["f"][SITE] = {"2025": True}
            show(f"{t} site last year", lambda: Simulation(situation=s7))
            show(f"{t} site rent falls by all", lambda: Simulation(situation=base(tenure=t, **{SITE: (True, True, None)}), reform={"gov.contrib.policyengine.economy.rent": {str(Y): -1}}))
            for y in (2013, 2014, 2035):
                show(f"{t} site {y}", lambda: Simulation(situation=base(y, tenure=t, **{SITE: (True, True, None)})), y)
    pytest.fail("\n".join(lines), pytrace=False)
