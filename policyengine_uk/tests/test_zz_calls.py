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
split = [{"employment_income": 14_000, "basic_state_pension": 5_000, "additional_state_pension": 2_000, "property_income": 3_000}, {"employment_income": 8_000}]
FIVE = ["universal_credit", "pension_credit", "housing_benefit", "household_net_income"]


def lsr(*fam):
    span = "2024-01-01.2100-12-31"
    d = {
        "gov.simulation.labour_supply_responses.income_elasticity": {span: -0.05},
        "gov.simulation.labour_supply_responses.substitution_elasticity": {span: 0.25},
        "gov.hmrc.income_tax.rates.uk[0].rate": {span: 0.21},
    }
    return lambda: values(Simulation(situation=sit(2026, *fam), reform=d), 2026, ["employment_income_behavioral_response", "marriage_allowance", "household_net_income"])


def tax_only(y, names=("income_tax",)):
    def run():
        fam = [((50, 29), M, *earn), ((50, 29), C, *earn)]
        return values(Simulation(situation=sit(y, *fam)), y, names)
    return run


def stray_year():
    s = sit(2026, ((50, 29), {"is_married": {2012: True, 2026: True}}), ((50, 29), {"is_couple": {2012: True, 2026: True}}))
    return values(Simulation(situation=s), 2026)


def export():
    sim = Simulation(situation=sit(2025, *MIX))
    one = values(sim, 2025)
    again = values(Simulation(dataset=sim.to_input_dataframe()), 2025)
    return f"{one == again} {one} >> {again}"


def frame3():
    df = pd.DataFrame({
        "person_id__2026": [1, 2, 3, 4, 5, 6], "person_benunit_id__2026": [1, 1, 2, 2, 3, 3],
        "person_household_id__2026": [1, 1, 2, 2, 3, 3], "age__2026": [50, 29, 50, 29, 50, 48],
        "is_married__2026": [True, True, False, False, False, False],
        "is_couple__2026": [False, False, True, True, False, False],
        "person_weight__2026": [1.0] * 6, "household_weight__2026": [1.0] * 6, "benunit_weight__2026": [1.0] * 6,
    })
    return values(Simulation(dataset=df), 2026, NAMES[:4])


T, F = {"is_claimant_or_partner": True}, {"is_claimant_or_partner": False}
run = lambda *fam, rent=15_000, names=NAMES: (lambda: values(Simulation(situation=sit(2026, *fam, rent=rent)), 2026, names))


def mixed(y, a, b, sp, pay, entry, rent=6_000):
    return lambda: values(Simulation(situation=sit(y, ((a, b), entry, {"state_pension": sp}, {"employment_income": pay}), rent=rent)), y, FIVE)


def shared():
    s = sit(2026, ((50, 29), M), ((33,), {}), rent=0)
    s["households"] = {"h": {"members": ["0_0", "0_1", "1_0"], "region": {2026: "NORTH_EAST"}, "savings": {2026: 18_000}}}
    return values(Simulation(situation=s), 2026)


CASES = {f"tax{y}": tax_only(y) for y in (1995, 2005, 2010, 2012, 2014)}
CASES |= {f"mix{y}_{a}_{b}_{sp}_{pay}": mixed(y, a, b, sp, pay, M) for y in (2017, 2024, 2026) for a, b in ((70, 45), (67, 46)) for sp, pay in ((0, 0), (5_200, 0), (5_200, 7_200))}
CASES |= {
    "mix_narrow": mixed(2026, 70, 55, 5_200, 0, M), "mix_nr": mixed(2026, 70, 45, 5_200, 0, M, rent=0), "stray": stray_year, "export": export, "frame3": frame3, "shared": shared,
    "fix_second_only": run(((50, 31), S, {}, F)), "fix_both": run(((50, 31), S, T, F)),
    "fix_second_beside": run(((50, 31), S, {}, F), ((50, 48), {}), ((40,), {})), "fix_both_beside": run(((50, 31), S, T, F), ((50, 48), {}), ((40,), {})),
    "lsr_wide": lsr(((50, 29), M, *earn)), "lsr_wide_prop": lsr(((50, 29), M, *prop)), "lsr_wide_two": lsr(((50, 29), M, *prop), ((50, 29), C, *earn), ((30,), {})),
    "lsr_narrow": lsr(((50, 31), M, *prop)), "lsr_split_wide": lsr(((70, 50), M, *split)), "lsr_split_narrow": lsr(((70, 55), M, *split)),
    "body1": run(((50, 29), M), rent=6_000), "tie1": run(((50, 29, 29), M, {}, {"employment_income": 90_000}, {}), rent=6_000), "tie2": run(((50, 29, 29), M, {}, {}, {"employment_income": 90_000}), rent=6_000),
    "sep": run(((40, 17), C), ((40, 16, 17), R), rent=6_000),
}


@pytest.mark.parametrize("part", range(6))
def test_calls(part):
    lines = []
    for name in list(CASES)[part::6]:
        try:
            text = CASES[name]()
        except BaseException as e:  # noqa: BLE001
            text = f"STOPS {type(e).__name__}: {str(e)[:120]!r}"
        lines.append(f"@@{name} {text}"[:390])
    pytest.fail("\n".join(lines), pytrace=False)
