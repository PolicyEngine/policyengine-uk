"""Throwaway look at calculations that must go on working, not for merging."""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation

NAMES = ["is_claimant_or_partner", "is_couple", "universal_credit", "pension_credit", "household_net_income"]


def sit(year, *families, rent=15_000, extra=None, together=False):
    r = {"people": {}, "benunits": {}, "households": {}}
    for i, (ages, entry, *own) in enumerate(families):
        own = own or [{}] * len(ages)
        names = [f"{i}_{k}" for k in range(len(ages))]
        for n, a, o in zip(names, ages, own):
            r["people"][n] = {"age": {year: a}} | {k: {year: v} for k, v in o.items()}
        r["benunits"][f"b{i}"] = {"members": names} | {
            k: (v if isinstance(v, dict) else {year: v}) for k, v in entry.items()
        }
        r["households"][f"h{i}"] = {
            "members": names,
            "region": {year: "NORTH_EAST"},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "rent": {year: rent},
        }
    return r | (extra or {})


def values(sim, year, names=NAMES):
    out = []
    for n in names:
        v = np.asarray(sim.calculate(n, year))
        out.append("/".join(f"{float(x):.2f}".rstrip("0").rstrip(".") for x in v))
    return " | ".join(out)


M, C, R, S = {"is_married": True}, {"is_couple": True}, {"relation_type": "COUPLE"}, {"relation_type": "SINGLE"}
MIX = [((50, 29), M), ((50, 29), C), ((50, 31), {})]


def year_case(y):
    return lambda: values(Simulation(situation=sit(y, *MIX)), y)


def axes():
    s = sit(2026, *MIX, extra={"axes": [[{"name": "employment_income", "count": 3, "min": 0, "max": 9000, "period": 2026}]]})
    return values(Simulation(situation=s), 2026)


def two_years():
    e = {"is_married": {2025: True, 2026: True}}
    s = sit(2025, ((50, 29), e), ((50, 29), {"is_couple": {2025: True, 2026: False}}))
    for p in s["people"].values():
        p["age"][2026] = p["age"][2025]
    for h in s["households"].values():
        for k in ("region", "tenure_type", "rent"):
            h[k][2026] = h[k][2025]
    sim = Simulation(situation=s)
    return values(sim, 2025) + " || " + values(sim, 2026)


def odd_period(p):
    def run():
        s = sit(2026, ((50, 29), {"is_married": {p: True}}), ((50, 29), {"is_couple": {p: True}}))
        return values(Simulation(situation=s), 2026)
    return run


def reform(d):
    return lambda: values(Simulation(situation=sit(2026, *MIX), reform=d), 2026)


def clone_branch():
    sim = Simulation(situation=sit(2026, *MIX))
    a = values(sim.clone(), 2026)
    b = values(sim.get_branch("x"), 2026)
    return f"{a == b == values(sim, 2026)} {a}"


def export():
    sim = Simulation(situation=sit(2026, *MIX))
    df = sim.to_input_dataframe()
    again = Simulation(dataset=df)
    return values(again, 2026)


def frame():
    n = 4
    df = pd.DataFrame({
        "person_id__2026": [1, 2, 3, 4], "person_benunit_id__2026": [1, 1, 2, 2],
        "person_household_id__2026": [1, 1, 2, 2], "age__2026": [50, 29, 50, 29],
        "is_married__2026": [True, True, False, False], "person_weight__2026": [1.0] * n,
        "household_weight__2026": [1.0] * n, "benunit_weight__2026": [1.0] * n,
    })
    return values(Simulation(dataset=df), 2026, NAMES[:3])


def neutral():
    def change(sim):
        sim.tax_benefit_system.neutralize_variable("is_married")
    from policyengine_core.reforms import Reform
    class r(Reform):
        def apply(self):
            self.neutralize_variable("is_couple")
    return values(Simulation(situation=sit(2026, *MIX), reform=r), 2026)


def respond(*fam):
    def run():
        d = {"gov.simulation.labor_supply_responses.elasticities.income": {"2026": -0.05},
             "gov.simulation.labor_supply_responses.elasticities.substitution.all": {"2026": 0.25},
             "gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.22}}
        s = sit(2026, *fam)
        return values(Simulation(situation=s, reform=d), 2026)
    return run


def mtr(*fam):
    return lambda: values(Simulation(situation=sit(2026, *fam)), 2026, ["marginal_tax_rate", "income_tax", "marriage_allowance", "household_net_income"])


def poor_entries():
    s = sit(2026, ((50, 29), {"is_married": None}), ((50, 29), C), ((50, 29), {"relation_type": None}))
    return values(Simulation(situation=s), 2026)


def one_person():
    s = sit(2026, ((50,), C), ((17,), R), ((10, 12), C), ((15, 16), R), ((17, 17), C), ((66, 17), C))
    return values(Simulation(situation=s), 2026)


def no_benunit():
    s = {"people": {"a": {"age": 50}, "b": {"age": 29}}, "households": {"h": {"members": ["a", "b"]}}}
    return values(Simulation(situation=s), 2026)


earn = [{"employment_income": 30_000}, {"employment_income": 8_000}]
prop = [{"employment_income": 30_000, "property_income": 3_000, "dividend_income": 4_000}, {"employment_income": 8_000, "savings_interest_income": 9_000}]
CASES = {f"y{y}": year_case(y) for y in (1995, 2005, 2010, 2012, 2014, 2015, 2016, 2019, 2021, 2022, 2030, 2040, 2070)}
CASES |= {
    "axes": axes, "two_years": two_years, "clone": clone_branch, "export": export, "frame": frame,
    "neutral": neutral, "none": poor_entries, "young": one_person, "nobu": no_benunit,
    "p_year:2024:3": odd_period("year:2024:3"), "p_month": odd_period("2026-04"), "p_month12": odd_period("month:2026-01:12"),
    "p_eternity": odd_period("ETERNITY"),
    "ref_gap": reform({"gov.dwp.universal_credit.standard_allowance.amount.COUPLE_OLD": {"2026": 700}}),
    "lsr_m": respond(((50, 29), M, *earn)), "lsr_prop": respond(((50, 29), M, *prop)),
    "lsr_narrow": respond(((50, 31), M, *prop)), "lsr_mix": respond(((50, 29), M, *prop), ((50, 29), C, *earn)),
    "mtr_m": mtr(((50, 29), M, *earn), ((50, 29), C, *prop)), "mtr_nar": mtr(((50, 31), M, *earn)),
    "roles": lambda: values(Simulation(situation=sit(2026, ((50, 29), C, {"is_claimant_or_partner": True}, {"is_claimant_or_partner": False}), ((50, 29), M), ((50, 31), S))), 2026),
    "roles_uc": lambda: values(Simulation(situation=sit(2026, ((50, 29, 28), C, {"is_uc_claimant": True}, {"is_uc_claimant": False}, {"is_uc_claimant": False}))), 2026),
    "single_alone": lambda: values(Simulation(situation=sit(2026, ((50, 31), S))), 2026),
    "nc_alone": lambda: values(Simulation(situation=sit(2026, ((50, 31), {"is_couple": False}))), 2026),
    "nc_all": lambda: values(Simulation(situation=sit(2026, ((50, 31), S), ((50, 31), R), ((40, 21), S))), 2026),
    "single_fix": lambda: values(Simulation(situation=sit(2026, ((50, 31), S, {}, {"is_claimant_or_partner": False}))), 2026),
    "p17m": lambda: values(Simulation(situation=sit(2026, ((35, 17, 5), M), rent=6000)), 2026),
    "p17c": lambda: values(Simulation(situation=sit(2026, ((35, 17, 5), C), rent=6000)), 2026),
    "sib17": lambda: values(Simulation(situation=sit(2026, ((40, 17, 16), C), ((40, 17), R), ((40, 38, 17), C), rent=6000)), 2026),
    "one_adult": lambda: values(Simulation(situation=sit(2026, ((50,), C), ((50, 10), C))), 2026),
    "pens80_75": lambda: values(Simulation(situation=sit(2026, ((80, 75), {}), ((50, 29), R), rent=0)), 2026),
    "pay90": lambda: values(Simulation(situation=sit(2026, ((50, 29, 5), M, {"employment_income": 20_000}, {"employment_income": 90_000}, {}), rent=6000)), 2026),
}


@pytest.mark.parametrize("part", range(8))
def test_calls(part):
    lines = []
    for name in list(CASES)[part::8]:
        try:
            text = CASES[name]()
        except BaseException as e:  # noqa: BLE001
            text = f"STOPS {type(e).__name__}: {str(e)[:120]!r}"
        lines.append(f"@@{name} {text}"[:390])
    pytest.fail("\n".join(lines), pytrace=False)
