"""Throwaway probes: each fails on purpose with its figures."""

import random
import traceback

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.tests import test_severe_disability_premium_lodgers as t

SDP = "severe_disability_premium"
PA = "pension_age_severe_disability_premium"
PAYS = "pays_rent_to_householder"
DISREGARD = "housing_benefit_special_earnings_disregard_eligible"


def neutral(name):
    class neutralised(Reform):
        def apply(self):
            self.neutralize_variable(name)

    return neutralised


def show(sim, year=2025, n=2, names=(t.IS_AMOUNT, t.HB_PREMIUM, t.HB_AMOUNT)):
    out = []
    for name in names:
        try:
            out.append([round(float(x), 2) for x in sim.calculate(name, year)[:n]])
        except Exception as e:
            out.append(repr(e)[:120])
    return out


def report(cases):
    lines = []
    for label, make in cases:
        try:
            lines.append(f"{label}: {make()}")
        except Exception:
            lines.append(f"{label}: ERR {traceback.format_exc()[-300:]!r}")
    packed = [""]
    for x in lines:
        if len(packed[-1]) + len(x) > 370:
            packed.append("")
        packed[-1] += x + " ; "
    raise AssertionError("\n" + "\n".join("Error: " + x for x in packed))


def other(**entry):
    return [([dict(age=50)], {}), ([dict(age=30, **entry)], {})], {}


H = t.host_home
L = t.LODGER


def test_reviewer():
    partner = [dict(age=30, pays_rent_to_householder=True), dict(age=29)]
    couple = t.couple_with_a_patient(L, **{SDP: 5000})
    report(
        [
            ("alone", lambda: show(t.simulate(H(L)))),
            ("beside", lambda: show(t.simulate(H(L), other(pays_rent_to_householder=True)))),
            ("partner entered", lambda: show(t.simulate(H(*partner)))),
            ("pension 5000", lambda: show(t.simulate(H(L, host=t.PENSIONER, **{PA: 5000})))),
            ("hospital 5000", lambda: show(t.simulate(couple))),
        ]
    )


def test_reforms():
    def r(home, reform, *more):
        return lambda: show(t.simulate(home, *more, reform=reform))

    dead = {"gov.abolitions." + SDP: {"2025-01-01.2030-12-31": True}}
    flat = {"gov.dwp.disability_premia.severe_single": {"2025-01-01.2030-12-31": 0}}
    pen = H(L, host=t.PENSIONER)
    report(
        [
            ("SDP neutralised, no lodger", r(H(dict(age=17)), neutral(SDP))),
            ("SDP neutralised, lodger", r(H(L), neutral(SDP))),
            ("SDP neutralised, lodger, pensioner", r(pen, neutral(SDP))),
            ("SDP neutralised, pensioner alone", r(H(dict(age=17), host=t.PENSIONER), neutral(SDP))),
            ("PA neutralised, pensioner alone", r(H(dict(age=17), host=t.PENSIONER), neutral(PA))),
            ("PA neutralised, pensioner lodger", r(pen, neutral(PA))),
            ("SDP abolished, no lodger", r(H(dict(age=17)), dead)),
            ("SDP abolished, lodger", r(H(L), dead)),
            ("rate 0, lodger", r(H(L), flat)),
            ("PAYS neutralised", r(H(L), neutral(PAYS))),
            ("PAYS neutralised, beside", r(H(L), neutral(PAYS), other(pays_rent_to_householder=True))),
            ("HB_BEFORE neutralised", r(H(L), neutral(t.HB_BEFORE))),
            ("IS_PREMIUM neutralised", r(H(L), neutral(t.IS_PREMIUM))),
            ("HB_BEFORE neutralised, beside", r(H(L), neutral(t.HB_BEFORE), ([([dict(age=50)], {t.HB_BEFORE: 1})], {}))),
            ("total neutralised", r(H(L), neutral("working_age_benefits_premiums"))),
            ("total neutralised no lodger", r(H(dict(age=17)), neutral("working_age_benefits_premiums"))),
        ]
    )


def test_reforms_applied_later():
    def later(name, *more):
        def run():
            s = t.simulate(H(L), *more)
            s.apply_reform(neutral(name))
            return show(s)

        return run

    o = other(pays_rent_to_householder=True)
    report([(n + w, later(n, *m)) for n in (PAYS, SDP, t.HB_BEFORE) for w, m in (("", ()), (" beside", (o,)))])


def situation(spelling, value=True, axes=None, plain=False):
    sit = {
        "people": {
            "a": {"age": {"2025": 40}, "is_disabled_for_benefits": {"2025": True}, "pip_dl_category": {"2025": "STANDARD"}},
            "b": {"age": {"2025": 30}, "rent_paid_as_lodger": {"2025": 1040}},
            "c": {"age": {"2025": 50}},
            "d": {"age": {"2025": 30}},
        },
        "benunits": {k: {"members": [k]} for k in "abcd"},
        "households": {"h": {"members": ["a", "b"]}, "i": {"members": ["c", "d"]}},
    }
    if spelling is not None:
        sit["people"]["d"][PAYS] = value if plain else {spelling: value}
    if axes:
        sit["axes"] = axes
    return sit


def test_periods():
    def run(spelling, year, plain=False):
        return lambda: show(Simulation(situation=situation(spelling, plain=plain)), year, 4)

    cases = [(f"none {y}", run(None, y)) for y in (2024, 2025, 2026, 2027)]
    for s in ("2025", "2024", "2026", "2025-01", "month:2025-01:12", "year:2025:1", "year:2025:2", "year:2024:3", "ETERNITY", "2025-01-01"):
        for y in (2025, 2026):
            cases.append((f"{s} {y}", run(s, y)))
    cases.append(("plain 2025", run("x", 2025, True)))
    cases.append(("None 2025", lambda: show(Simulation(situation=situation("2025", None)), 2025, 4)))
    report(cases)


def test_axes():
    pay = [[{"name": "employment_income", "min": 0, "max": 100, "count": 3, "period": "2025", "index": 2}]]
    who = lambda i: [[{"name": "rent_paid_as_lodger", "min": 0, "max": 2000, "count": 3, "period": "2025", "index": i}]]
    names = (t.IS_AMOUNT, t.HB_AMOUNT)
    report(
        [
            ("axis pay", lambda: show(Simulation(situation=situation("2025", axes=pay)), n=12, names=names)),
            ("axis on lodger rent", lambda: show(Simulation(situation=situation("2025", axes=who(1))), n=12, names=names)),
            ("axis on lodger rent, none", lambda: show(Simulation(situation=situation(None, axes=who(1))), n=12, names=names)),
        ]
    )


def test_country():
    def run(country, *people, **family):
        fam, _ = H(*people, **family)
        return lambda: show(t.simulate((fam, {"country": country})), names=(t.IS_AMOUNT, t.HB_AMOUNT, t.HB_BEFORE, t.HB_PREMIUM, DISREGARD))

    host = {k: v for k, v in t.HOST.items() if k != "is_disabled_for_benefits"}
    cases = []
    for c in ("ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "UNKNOWN"):
        cases.append((c + " lodger", run(c, L, host=host)))
        cases.append((c + " child", run(c, dict(age=17), host=host)))
    report(cases)


@pytest.mark.parametrize("year", [2014, 2016, 2020, 2027])
@pytest.mark.parametrize("rent", [False, True])
def test_drawn(year, rent):
    """Alone and beside another, in other years and with household rent."""
    draw = random.Random(year + rent)
    homes = []
    for _ in range(150):
        families, household = t.draw_home(draw)
        if rent:
            household = dict(household, rent=draw.choice([0, 5200, 9000]), tenure_type=draw.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"]))
            for people, inputs in families[1:]:
                if draw.random() < 0.3:
                    inputs["liable_for_share_of_household_rent"] = True
                if draw.random() < 0.3:
                    inputs["non_dependant_normally_resides_with"] = draw.choice(["EVERY_JOINT_OCCUPIER", "HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"])
                for p in people:
                    if draw.random() < 0.2:
                        p["personal_rent"] = draw.choice([0, 520, 1040])
        homes.append((families, household))
    alone = t.simulate(*homes, year=year)
    bad = []
    for entry in (True, False):
        beside = t.simulate(*homes, other(pays_rent_to_householder=entry), year=year)
        for name in t.OUTPUTS:
            a = np.asarray(alone.calculate(name, year))
            b = np.asarray(beside.calculate(name, year))[: len(a)]
            if not np.allclose(a, b, atol=0.01):
                bad.append((entry, name, int((abs(a - b) > 0.01).sum())))
    assert not bad, f"Error: {bad}"
    shared = np.asarray(alone.calculate(SDP, year))
    assert (np.asarray(alone.calculate(t.IS_PREMIUM, year)) >= shared - 0.01).all()


def test_figures():
    """The same drawn homes on main and here."""
    draw = random.Random(77)
    homes = [t.draw_home(draw) for _ in range(300)]
    s = t.simulate(*homes)
    lines = []
    for name in (t.IS_AMOUNT, t.HB_AMOUNT):
        v = [int(round(float(x))) for x in s.calculate(name, 2025)]
        for i in range(0, len(v), 60):
            lines.append((f"FIG {name[:2]} {i:04d}", lambda c=v[i : i + 60]: " ".join(map(str, c))))
    report(lines)


def test_more():
    ded = "housing_benefit_non_dep_deductions"
    names = (t.IS_AMOUNT, t.HB_PREMIUM, ded)

    def tenant(*more):
        fam, _ = H(L)
        fam = [(fam[0][0], {**fam[0][1], "benunit_rent": 5200}), fam[1]]
        return lambda: show(t.simulate((fam, {"rent": 5200, "tenure_type": "RENT_PRIVATELY"}), *more), names=names)

    def claim(relationship):
        fams = [
            ([dict(age=60, is_household_head=True)], {}),
            ([dict(t.HOST, rent_paid_as_lodger=1040)], t.CLAIM),
            ([dict(age=30, rent_paid_as_lodger=1040, householder_relationship=relationship)], {}),
        ]
        return lambda: show(t.simulate((fams, {})), n=3, names=(t.IS_PREMIUM, t.HB_PREMIUM))

    report(
        [
            ("tenant alone", tenant()),
            ("tenant beside", tenant(other(pays_rent_to_householder=False))),
            ("tenant beside true", tenant(other(pays_rent_to_householder=True))),
            ("co-lodger unrelated", claim("UNKNOWN")),
            ("co-lodger relative of landlord", claim("CLOSE_RELATIVE")),
        ]
    )
