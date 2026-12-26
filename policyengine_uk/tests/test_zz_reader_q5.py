import hashlib
import random

import numpy as np
import pytest
from policyengine_core.model_api import Reform, Variable

from policyengine_uk import Simulation
from policyengine_uk.reforms.cps import marriage_tax_reforms as m

CHARGE = "gov.contrib.conservatives.cb_hitc_household"
CPS = "gov.contrib.cps.marriage_tax_reforms."
EXP = CPS + "expanded_ma.remove_income_condition"
NEU = CPS + "marriage_neutral_it.neutralise_income_tax"
AGE = CPS + "marriage_neutral_it.max_child_age"
RATE = CPS + "expanded_ma.ma_rate"
BONUS = "gov.contrib.scotland.scottish_child_payment.in_effect"
REP = "gov.contrib.policyengine.disable_simulated_benefits"
BUD = "gov.dhsc.spending"
BASIC = "gov.hmrc.income_tax.rates.uk[0].rate"


def fam(a=70_000, b=0, child=0, region="LONDON", years=(2025, 2026, 2027), **extra):
    y = lambda v: {k: v for k in years}
    p = {
        "a": {"age": y(40), "employment_income": y(a)},
        "b": {"age": y(38), "employment_income": y(b)},
        "c": {"age": y(child), "employment_income": y(0)},
    }
    for k, v in extra.items():
        p["a"][k] = y(v)
        p["b"][k] = y(0)
        p["c"][k] = y(0)
    return {
        "people": p,
        "benunits": {"f": {"members": ["a", "b", "c"], "is_married": y(True)}},
        "households": {"h": {"members": ["a", "b", "c"], "region": y(region)}},
    }


def tax(s, y=2026):
    return round(float(s.calculate("income_tax", y).sum()), 2)


def chg(s, y=2026):
    return round(float(s.calculate("CB_HITC", y).sum()), 2)


class flat(Reform):
    """A caller's own charge: 100 pounds flat."""

    def apply(self):
        class CB_HITC(Variable):
            def formula(person, period, parameters):
                return person("is_higher_earner", period) * 100.0

        self.update_variable(CB_HITC)


class nocharge(Reform):
    def apply(self):
        self.neutralize_variable("CB_HITC")


class ownscp(Reform):
    def apply(self):
        class scottish_child_payment(Variable):
            def formula(person, period, parameters):
                return 77.0

        self.update_variable(scottish_child_payment)


class setneu(Reform):
    def apply(self):
        self.parameters.get_child(NEU).update(period="year:2026:10", value=True)


def built(ref, y=2026, f=tax, **k):
    return lambda: f(Simulation(situation=fam(**k), reform=ref), y)


def late(ref, y=2026, f=tax, start=None, **k):
    def go():
        s = Simulation(situation=fam(**k), reform=start) if start else Simulation(situation=fam(**k))
        f(s, y)
        for r in ref if isinstance(ref, list) else [ref]:
            s.apply_reform(r)
        return f(s, y)

    return go


def scp(s, y):
    return round(float(s.calculate("scottish_child_payment", y).sum()), 2)


def refused_class():
    s = Simulation(situation=fam())
    out = []
    for _ in range(2):
        try:
            s.apply_reform(setneu)
            out.append("ok")
        except ValueError:
            out.append("refused")
    return out, bool(s.tax_benefit_system.parameters.get_child(NEU)(2027)), tax(s)


def reported(ref, late_=None):
    s = Simulation(
        situation=fam(45_000, 45_000, universal_credit_reported=1234.0, child_benefit_reported=900.0),
        reform=ref,
    )
    if late_:
        s.apply_reform(late_)
    return [
        round(float(s.calculate(v, y).sum()), 2)
        for y in (2025, 2026, 2027)
        for v in ("universal_credit", "child_benefit", "CB_HITC", "household_net_income")
    ]


def budget(ref, late_=None):
    s = Simulation(situation=fam(45_000, 45_000, nhs_spending=1e9), reform=ref)
    if late_:
        s.apply_reform(late_)
    return [round(float(s.calculate(v, y).sum()), 0) for y in (2026, 2027) for v in ("nhs_spending", "CB_HITC")]


neu5 = m.create_marriage_neutral_income_tax_reform(max_child_age=5)
exp5 = m.create_expanded_ma_reform(max_child_age=5)
W = dict(a=45_000, b=45_000)
P = {
    "base tax25": built(None, 2025),
    "base tax26": built(None),
    "base tax27": built(None, 2027),
    "base 30k tax27": built(None, 2027, a=30_000),
    "neu 25+26 only, tax26": built({NEU: {"2025": True, "2026": True}}),
    "neu 25+26 only, tax27": built({NEU: {"2025": True, "2026": True}}, 2027),
    "neu key 2025 only, tax27": built({NEU: {"2025": True}}, 2027),
    "neu False 2025, tax27": built({NEU: {"2025": False}}, 2027),
    "exp 25+26 only, tax27": built({EXP: {"2025": True, "2026": True}}, 2027),
    "rate.5 25+26 only 30k, tax27": built({RATE: {"2025": 0.5, "2026": 0.5}}, 2027, a=30_000),
    "neu 2026 on built": built({NEU: {"2026": True}}),
    "neu 2026-..2100 built": built({NEU: {"2026-01-01.2100-12-31": True}}),
    "neu 2025-..2100 built": built({NEU: {"2025-01-01.2100-12-31": True}}),
    "charge + own class built": built(({CHARGE: True}, flat), f=chg, **W),
    "charge26 + own class built": built(({CHARGE: {"2026": True}}, flat), f=chg, **W),
    "charge + own class late": late(({CHARGE: {"2026": True}}, flat), f=chg, **W),
    "own class then charge late": late([flat, {CHARGE: {"2026": True}}], f=chg, **W),
    "charge + neutralised built": built(({CHARGE: True}, nocharge), f=chg, **W),
    "charge + neutralised late": late(({CHARGE: {"2026": True}}, nocharge), f=chg, **W),
    "neutralised built (70k)": built(nocharge, f=chg),
    "bonus + own class built": built(({BONUS: {"2027": True}}, ownscp), 2027, scp, a=15_000, region="SCOTLAND"),
    "bonus + own class late": late(({BONUS: {"2027": True}}, ownscp), 2027, scp, a=15_000, region="SCOTLAND"),
    "neu+age switch + own age class late": late(({NEU: {"2026": True}, AGE: {"2026": 5}}, neu5), child=3),
    "neu switch + own age class late": late(({NEU: {"2026": True}}, neu5), child=3),
    "neu switch + own age class built": built(({NEU: {"2026": True}}, neu5), child=3),
    "exp switch + own age class late": late(({EXP: {"2026": True}}, exp5), child=3),
    "exp switch + own age class built": built(({EXP: {"2026": True}}, exp5), child=3),
    "exp class, then switch": late([m.expanded_ma_reform, {EXP: {"2026": True}}]),
    "neu class, then switch": late([m.marriage_neutral_it_reform, {NEU: {"2026": True}}]),
    "switch, then neu class": late([{NEU: {"2026": True}}, m.marriage_neutral_it_reform]),
    "exp class + rate 1 late": late((m.expanded_ma_reform, {RATE: {"2026": 1.0}})),
    "exp class + rate 1 built": built((m.expanded_ma_reform, {RATE: {"2026": 1.0}})),
    "neu built, age alone late": late({AGE: 5}, start={NEU: True}, child=9),
    "age only late, no reform": late({AGE: 5}),
    "age only 2026 built, no reform": built({AGE: {"2026": 5}}),
    "class setting switch + class, built": built((setneu, m.marriage_neutral_it_reform)),
    "class setting switch + class, late": late((setneu, m.marriage_neutral_it_reform)),
    "class, class setting switch, built": built((m.marriage_neutral_it_reform, setneu)),
    "refused class twice": refused_class,
    "reported built": lambda: reported({REP: True}),
    "reported+charge built": lambda: reported({REP: True, CHARGE: True}),
    "reported+charge late": lambda: reported({REP: True}, {CHARGE: {"2026": True}}),
    "charge built": lambda: reported({CHARGE: True}),
    "budget built": lambda: budget({BUD: {"2027": 250.0}}),
    "budget+charge built": lambda: budget({BUD: {"2027": 250.0}, CHARGE: True}),
    "budget+charge late": lambda: budget({BUD: {"2027": 250.0}}, {CHARGE: {"2026": True}}),
    "charge at 2022 built scalar": lambda: chg(Simulation(situation=fam(years=(2022,), **W), reform={CHARGE: True}), 2022),
}


def drawn(seed, year, n=40):
    r = random.Random(seed * 10000 + year)
    people, bens, hhs = {}, {}, {}
    pens = lambda: r.choice([0, 0, 0, 40, 5000, 20000])
    inc = lambda: r.choice([0, 0, 9000, 12570, 12571, 24000, 45000, 50000, 50270, 60000, 60001, 80000, 100000, 125140, 199]) + r.choice([0, 0, r.randrange(0, 9000)])
    for i in range(n):
        region = r.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"])
        hm = []
        for f in range(r.choice([1, 1, 2])):
            mem = []
            ads = r.choice([1, 2, 2])
            for a in range(ads):
                k = f"p{i}_{f}_{a}"
                mem.append(k)
                people[k] = dict(
                    age=r.choice([19, 28, 35, 45, 59, 67, 80]),
                    employment_income=inc(),
                    self_employment_income=r.choice([0, 0, 0, -8000, 7000, 30000]),
                    private_pension_income=pens(),
                    savings_interest_income=r.choice([0, 0, 900, 6000]),
                    dividend_income=r.choice([0, 0, 1500, 20000]),
                    property_income=r.choice([0, 0, 0, 1000, 12000]),
                    employee_pension_contributions=r.choice([0, 0, 3000]),
                    gift_aid=r.choice([0, 0, 0, 500]),
                    universal_credit_reported=r.choice([0, 0, 0, 5200]),
                    child_benefit_reported=r.choice([0, 0, 1300]),
                )
            for c in range(r.choice([0, 1, 1, 2, 3])):
                k = f"c{i}_{f}_{c}"
                mem.append(k)
                people[k] = {**{q: 0 for q in people[mem[0]]}, "age": r.choice([0, 0, 1, 5, 9, 15])}
            bens[f"b{i}_{f}"] = {"members": mem, "is_married": {year: ads == 2 and r.random() < 0.7}}
            hm += mem
        hhs[f"h{i}"] = {"members": hm, "region": {year: region}, "rent": {year: r.choice([0, 6000, 12000])}}
    return {
        "people": {k: {q: {year: v} for q, v in d.items()} for k, d in people.items()},
        "benunits": bens,
        "households": hhs,
    }


OPT = {
    "none": (None, None),
    "basic25": ({BASIC: 0.25}, None),
    "charge": ({CHARGE: True}, None),
    "charge2526": ({CHARGE: {"2025": True, "2026": True}}, None),
    "chargelate": (None, {CHARGE: True}),
    "bonuslate": (None, {BONUS: True}),
    "bonus": ({BONUS: True}, None),
    "neu": ({NEU: True}, None),
    "exp": ({EXP: True, RATE: 0.5}, None),
}


def cell(opt, year):
    b, l = OPT[opt]
    s = Simulation(situation=drawn(7, year), reform=b) if b else Simulation(situation=drawn(7, year))
    if l:
        s.calculate("household_net_income", year)
        s.apply_reform(l)
    v = [np.round(s.calculate(x, year), 2).astype(float) for x in ("household_net_income", "income_tax", "CB_HITC", "scottish_child_payment", "universal_credit")]
    h = hashlib.md5(b"".join((x + 0.0).tobytes() for x in v)).hexdigest()[:6]
    return f"{h}:{v[0].sum():.0f}:{v[2].sum():.0f}:{v[3].sum():.0f}"


def test_probes():
    out = []
    for k, f in P.items():
        try:
            r = f()
        except Exception as e:
            r = f"{type(e).__name__}: {str(e)[:110]}"
        out.append(f"@P {k} => {r}")
    pytest.fail("\n" + "\n".join(out))


@pytest.mark.parametrize("opt", list(OPT))
def test_drawn(opt):
    out = [f"{y} {cell(opt, y)}" for y in range(2015, 2031)]
    pytest.fail(f"\n@D {opt} | " + " | ".join(out[:8]) + f"\n@D {opt} | " + " | ".join(out[8:]))
