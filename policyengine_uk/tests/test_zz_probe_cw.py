import numpy as np
import pytest

import policyengine_uk.tests.test_carer_support_payment_education_couples as m
from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

K = m.INPUT
CSP = "gov.social_security_scotland.carer_support_payment."


def build(couples, year, barred, changes=None, extra=None):
    people, benunits, households = {}, {}, {}
    for i, (country, partners) in enumerate(couples):
        names = [f"c{i}_{j}" for j in range(len(partners))]
        for name, person in zip(names, partners):
            inputs = person if barred else {**person, K: False}
            people[name] = {k: {year: v} for k, v in inputs.items()}
        benunits[f"b{i}"] = {"members": names, **(extra[i] if extra else {})}
        households[f"h{i}"] = {
            "members": names,
            "country": {year: country},
            "council_tax": {year: 1_500},
        }
    kw = {}
    if changes:
        kw["scenario"] = Scenario(parameter_changes=changes)
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        **kw,
    )


def report(text):
    for k in range(0, len(text), 370):
        print("E  " + text[k : k + 370])


def test_reviewer():
    young = {
        "age": 19,
        "care_hours": 35,
        "carers_allowance_reported": 4_000,
        "is_in_approved_training": True,
        K: True,
    }
    elder = {"age": 25, "care_hours": 35, "carers_allowance_reported": 4_000}
    for name, (a, b) in {
        "none": (None, None),
        "carer_support_payment_pre_overlap": (0, 4_495.40),
        "carer_support_payment_pre_couple_limit": (0, 4_495.40),
        "is_entitled_to_carer_benefit": (False, True),
        "carers_allowance_pre_couple_limit": (-100, -100),
        "carers_allowance_pre_overlap": (-1, 0),
    }.items():
        y = young if name == "none" else {**young, name: a}
        e = elder if name == "none" else {**elder, name: b}
        cs = [("SCOTLAND", [y, e]), ("SCOTLAND", [e, y])]
        for bar in (False, True):
            s = build(cs, 2026, bar)
            report(
                f"REV {name} bar={bar} "
                + " ".join(
                    f"{n[:14]}={np.round(s.calculate(n, 2026).astype(float), 2).tolist()}"
                    for n in (
                        m.SAME_PERSON,
                        "carer_support_payment",
                        "uc_carer_element",
                        "universal_credit",
                        "council_tax_reduction_carer_premium",
                    )
                )
            )
    raise AssertionError


def check(cs, year, changes=None, extra=None, tag=""):
    a, b = build(cs, year, False, changes, extra), build(cs, year, True, changes, extra)
    n = len(cs)
    unit = np.repeat(np.arange(n), [len(p) for _, p in cs])

    def tot(s, name):
        return np.bincount(unit, s.calculate(name, year).astype(float), n)

    out = []
    fa, fb = a.calculate(m.SAME_PERSON, year), b.calculate(m.SAME_PERSON, year)
    if (fa != fb).any():
        i = int(np.flatnonzero(fa != fb)[0])
        out.append(f"FLAG {int((fa != fb).sum())} {fa[i]}->{fb[i]} {cs[i]}")
    for name in (
        "is_entitled_to_carer_benefit",
        "carer_support_payment_pre_overlap",
        "carer_support_payment",
        "carers_allowance",
        "scottish_carer_supplement",
    ):
        x, y = tot(a, name), tot(b, name)
        up = y > x + 0.01
        if up.any():
            i = int(np.flatnonzero(up)[0])
            out.append(f"{name} up {int(up.sum())} {x[i]}->{y[i]} {cs[i]} {extra and extra[i]}")
    for name in m.CARER_AMOUNTS:
        x, y = a.calculate(name, year), b.calculate(name, year)
        up = y > x
        if up.any():
            i = int(np.flatnonzero(up)[0])
            out.append(f"{name} up {int(up.sum())} {x[i]}->{y[i]} same {fb[i]} {cs[i]} {extra and extra[i]}")
    changed = int((a.calculate("carer_support_payment", year) != b.calculate("carer_support_payment", year)).sum())
    report(f"{tag} {year}: csp changed {changed}; problems {len(out)}")
    for o in out:
        report("   " + o[:330])


REFORMS = {
    "rate0": {CSP + "rate": 0},
    "bar0": {CSP + "education_bar_age_limit": 0},
    "bar25": {CSP + "education_bar_age_limit": 25},
    "min18": {CSP + "min_age": 18},
    "limit0": {CSP + "earnings_limit": 0},
    "rate200": {CSP + "rate": 200},
    "reported": {"gov.contrib.policyengine.disable_simulated_benefits": True},
}


@pytest.mark.parametrize("name", list(REFORMS))
def test_reforms(name):
    for year, supplied in ((2025, None), (2026, None), (2027, "carers_allowance"), (2026, "carer_support_payment")):
        check(m.drawn_couples(300 + year, supplied), year, REFORMS[name], tag=f"{name} {supplied}")
    raise AssertionError


def test_mixed():
    rng = np.random.default_rng(77)
    for year in (2025, 2026, 2028, 2030, 2031):
        for names in range(3):
            names = list(rng.choice(list(m.SUPPLIED), 2, replace=False))
            cs, extra = [], []
            for country, ps in m.drawn_couples(int(rng.integers(1e6)), None):
                ps = [
                    {**p, **{k: m.SUPPLIED[k][rng.integers(2)] for k in names}} for p in ps
                ]
                if rng.integers(2):
                    ps.append(
                        {
                            "age": int(rng.choice([16, 17, 18, 19])),
                            "care_hours": 35,
                            "carers_allowance_reported": int(rng.choice([0, 4000])),
                            "is_claimant_or_partner": False,
                            K: True,
                            **{k: m.SUPPLIED[k][rng.integers(2)] for k in names},
                        }
                    )
                cs.append((country, ps))
                extra.append({})
            check(cs, year, None, extra, tag=f"mixed {names}")
        cs = m.drawn_couples(int(rng.integers(1e6)), None)
        flag = [{m.SAME_PERSON: {year: bool(rng.integers(2))}} for _ in cs]
        check(cs, year, None, flag, tag="flag supplied")
    raise AssertionError
