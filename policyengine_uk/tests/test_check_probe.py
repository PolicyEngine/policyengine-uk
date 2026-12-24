import signal
import warnings

import numpy as np
import pandas as pd
import pytest

from policyengine_core.periods import period
from policyengine_core.reforms import Reform
from policyengine_uk import Scenario, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset, filter_dataset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
LINES = []


def look(name, f):
    def late(*args):
        raise TimeoutError("took 100 s")

    signal.signal(signal.SIGALRM, late)
    signal.alarm(100)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            out = f()
    except BaseException as error:
        out = f"RAISED {type(error).__name__}: {str(error)[:230]}"
    finally:
        signal.alarm(0)
    LINES.append(f"{name} => {out}")


def v(sim, name, year=2026, every=False):
    a = np.asarray(sim.calculate(name, year))
    a = a.astype(float) if a.dtype.kind in "biuf" else a
    return [round(float(x), 2) for x in a] if every else round(float(a[0]), 2)


def show():
    pytest.fail("\n".join(LINES), pytrace=False)


import policyengine_uk.scenarios.uc_reform as uc
from policyengine_uk.tests.stored_draw_fixtures import one_person_units_frame

EL, DIS = "uc_LCWRA_element", "is_disabled_for_benefits"
ST, DR = "uc_receives_new_claimant_health_element", "uc_new_claimant_health_element_draw"
CAP = "uc_limited_capability_for_WRA"
P = "gov.dwp.universal_credit.rebalancing.protected_health_element"
ACT = "gov.dwp.universal_credit.rebalancing.active"
SHARE = "gov.dwp.universal_credit.rebalancing.new_claimant_share"
F = "gov.dwp.universal_credit.elements.disabled.amount"
OFF = {ACT: False}
Y = list(range(2025, 2034))


def one(dis=False, changes=None, region="LONDON", bu=None, adult=None, **kw):
    a = {"age": {2025: 40}, DIS: {2025: dis}}
    a.update(adult or {})
    return Simulation(
        situation={
            "people": {"a": a},
            "benunits": {"b": {"members": ["a"], **(bu or {})}},
            "households": {"h": {"members": ["a"], "region": {2025: region}}},
        },
        scenario=Scenario(parameter_changes=changes) if changes else None,
        **kw,
    )


def data(changes=None, count=3, draws=None, first=1, **cols):
    c = {CAP: {y: np.ones(count, dtype=bool) for y in range(2025, 2033)}, **cols}
    if draws is not None:
        c[DR] = np.asarray(draws, dtype=np.float32)
    ids = np.arange(first, first + count)
    return Simulation(
        dataset=one_person_units_frame(count=count, columns=c, ids=ids),
        scenario=Scenario(parameter_changes=changes) if changes else None,
    )


def el(s, years=(2026,)):
    r = [[round(x / 12, 2) for x in v(s, EL, y, True)] for y in years]
    return r[0] if len(r) == 1 else r


def same(a, b, names=(EL, "universal_credit")):
    bad = [(n, y, v(a, n, y, True), v(b, n, y, True)) for n in names for y in Y
           if v(a, n, y, True) != v(b, n, y, True)]
    return "same" if not bad else f"DIFFERS {bad[:3]}"


def nil(s):
    Scenario(parameter_changes={F: 0}).apply(s)
    return s


def edit(s, *sets):
    for name, year, value in sets:
        s.set_input(name, year, value)
    return s


def take(r, d):
    r.build_from_populations(d.populations)
    return r


def test_probe(monkeypatch):
    # 2798's report
    look("2798 P1 nil, off", lambda: v(edit(nil(one(True)), (DIS, 2025, [False])), EL))
    look("2798 P1 nil, on", lambda: v(edit(nil(one(False)), (DIS, 2025, [True])), EL))
    for b, a in ((0.9, 0.01), (0.01, 0.9)):
        look(f"2798 P1 draw {b}->{a}", lambda: (
            v(data(count=1, draws=[a]), EL), v(edit(data(count=1, draws=[b]), (DR, 2025, [a])), EL)))

    def holder():
        s = one()
        s.get_holder(EL).set_input(period(2026), [0.0])
        s.reset_calculations()
        return v(edit(s, (DIS, 2025, [True])), EL)
    look("2798 P1 holder nil", holder)

    def fails():
        s = edit(one(), (DIS, 2025, [True]))
        real = uc._store_rebalanced_award
        def bad(sim, year, award):
            if year == 2027:
                raise RuntimeError("x")
            real(sim, year, award)
        with monkeypatch.context() as m:
            m.setattr(uc, "_store_rebalanced_award", bad)
            try:
                s.calculate(EL, 2026)
            except RuntimeError:
                pass
        held = [float(s.get_holder(EL).get_array(period(y))[0]) for y in range(2026, 2033)]
        return held, same(s, one(True))
    look("2798 P2 failed store", fails)
    LSR = {"gov.simulation.labour_supply_responses.income_elasticity": {"2026": -0.1},
           "gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.25}}
    RESP = "employment_income_behavioral_response"
    work = {"employment_income": {2026: 20_000}}

    def response():
        new = one(True, LSR, adult=work)
        s = one(False, LSR, adult=work)
        for o in (s, s.baseline):
            o.set_input(DIS, 2025, [True])
        alone = edit(one(False, LSR, adult=work), (DIS, 2025, [True]))
        return [(v(x, RESP), v(x, "universal_credit")) for x in (new, s, alone)]
    look("2798 P2 response new, both, reform only", response)
    look("2798 P2 supplied at build", lambda: v(one(True, bu={EL: {2026: 3000}}), EL))
    # other people, years, nations, amounts
    for region in ("SCOTLAND", "NORTHERN_IRELAND", "WALES"):
        look(f"edit in {region}", lambda: same(edit(one(False, region=region), (DIS, 2025, [True])), one(True, region=region)))
    look("flag from 2028 only", lambda: same(edit(one(), (DIS, 2028, [True])), one(adult={DIS: {2025: False, 2028: True}})))
    look("age 70 later", lambda: same(edit(one(True), ("age", 2025, [70])), one(True, adult={"age": {2025: 70}})))
    look("pay 200k later", lambda: same(edit(one(True), ("employment_income", 2026, [200000])), one(True, adult={"employment_income": {2026: 200000}})))
    look("loss later", lambda: same(edit(one(True), ("self_employment_income", 2026, [-5000])), one(True, adult={"self_employment_income": {2026: -5000}})))
    look("status 2027 later", lambda: same(edit(one(True), (ST, 2027, [True])), one(True, bu={ST: {2027: True}})))
    look("edit and back", lambda: same(edit(one(True), (DIS, 2025, [False]), (DIS, 2025, [True])), one(True)))

    def deleted():
        s = one(True)
        s.delete_arrays(DIS)
        return el(s), v(s, DIS)
    look("flag deleted", deleted)

    def families(flags):
        return Simulation(situation={
            "people": {k: {"age": {2025: 40}, DIS: {2025: f}} for k, f in zip("abcd", flags)},
            "benunits": {"x": {"members": ["a", "b"]}, "y": {"members": ["c"]}, "z": {"members": ["d"]}},
            "households": {"h": {"members": ["a", "b", "c", "d"]}}})
    look("others in one household", lambda: (
        el(families([1, 0, 1, 0])), el(edit(families([1, 0, 1, 0]), (DIS, 2025, [0, 0, 1, 1]))),
        same(edit(families([1, 0, 1, 0]), (DIS, 2025, [0, 0, 1, 1])), families([0, 0, 1, 1]))))
    MIXED = {ACT: {"2026": False, "2027": True, "2028": False}}
    look("mixed years edit", lambda: same(edit(one(False, MIXED), (DIS, 2025, [True])), one(True, MIXED)))
    look("status in data for 2026 only, draw edited", lambda: el(edit(
        data(draws=[0.9] * 3, **{ST: {2026: np.array([False] * 3)}}), (DR, 2025, [0.01] * 3)), (2026, 2027)))
    e = float(np.float32(0.11))
    look("draw at the share", lambda: (e, el(data(count=1, draws=[e])), el(edit(data(count=1, draws=[0.9]), (DR, 2025, [e])))))

    def export():
        s = edit(one(), (DIS, 2025, [True]))
        f = s.to_input_dataframe()
        return {c: f[c].tolist() for c in f if c.startswith(EL)}, v(s, EL)
    look("export before a calculation", export)

    # 3265's report
    look("3265 P2 nil", lambda: (lambda r: (el(r), v(r, "universal_credit") / 12))(take(nil(one(True)), one(True, OFF))))

    def base_only():
        d = data(OFF)
        first = v(d.baseline, ST, 2026, True)
        d.baseline.set_input(ST, 2026, [True, False, True])
        r = take(data(count=1, first=11), d)
        return first, el(data()), el(r), el(r.baseline)
    look("3265 P2 baseline edit", base_only)

    def refusal():
        d = data(OFF, **{DR: {2029: np.array([0.05, 0.5, 0.95], dtype=np.float32)}})
        d.baseline = None
        before = d.get_array(DR, 2030)
        try:
            take(data(count=1, first=11), d)
        except ValueError as error:
            return before, d.get_array(DR, 2030), str(error)[180:330]
    look("3265 P3", refusal)

    def again():
        d = one(True)
        Scenario(parameter_changes={P: 500}).apply(d)
        uc.add_universal_credit_reform(d)
        r = take(one(), d)
        return d.changed_from_baseline, el(d), el(r), el(r.baseline)
    look("donor ran it again at 500", again)
    look("donor built at 500", lambda: (lambda r: (el(r), el(r.baseline)))(take(one(), one(True, {P: 500}))))

    def edited_parameter():
        d = one(True)
        d.tax_benefit_system.parameters.get_child(P).update(period="year:2026:1", value=500)
        uc.add_universal_credit_reform(d)
        r = take(one(), d)
        return d.changed_from_baseline, el(d), el(r), el(r.baseline)
    look("donor tree edited, run again", edited_parameter)
    look("on, off by year", lambda: [(y, el(one(True), (y,)), el(one(True, OFF), (y,))) for y in range(2026, 2033)])
    look("donor off, new claimants by year", lambda: el(one(True, bu={ST: {y: True for y in range(2026, 2033)}}), range(2026, 2033)))

    def lsr():
        r = take(one(False, LSR, adult={"employment_income": {2026: 9000}}), one(True, adult=work))
        new = one(True, LSR, adult=work)
        return [(v(x, RESP), v(x, "universal_credit")) for x in (r, new)]
    look("response after taking", lsr)

    def branch():
        d = one(True, OFF).get_branch("x")
        r = take(one().get_branch("x"), d)
        return el(r), el(r.baseline)
    look("named branch, donor off", branch)

    def own_baseline():
        s = one(True, OFF)
        r = take(s, s.baseline)
        return el(r), el(r.baseline)
    look("own baseline's people", own_baseline)
    look("own clone's people", lambda: (lambda s: (el(take(s, s.clone())), el(s.baseline)))(one(True, OFF)))

    class NeutraliseTax(Reform):
        def apply(self):
            self.neutralize_variable("income_tax")

    class NeutraliseElement(Reform):
        def apply(self):
            self.neutralize_variable(EL)

    def nt(cls, name):
        d = Simulation(situation={"people": {"a": {"age": {2025: 40}, DIS: {2025: True}, "employment_income": {2026: 30000}}}}, reform=cls)
        r = take(one(), d)
        return v(d, name), v(r, name), v(r.baseline, name), v(r.baseline.clone(), name)
    look("donor neutralises tax", lambda: nt(NeutraliseTax, "income_tax"))
    look("donor neutralises element", lambda: nt(NeutraliseElement, EL))

    def cycle():
        r = one()
        r.baseline.baseline = r.baseline
        take(r, one(True))
        return el(r), el(r.baseline)
    look("baseline is its own baseline", cycle)

    def none():
        r = one()
        r.baseline = None
        take(r, one(True, OFF))
        return el(r), r.baseline
    look("no baseline", none)

    def chain():
        a = data(OFF, draws=[0.05, 0.5, 0.95])
        b = take(data({SHARE: 0.6}, count=1, first=11), a)
        c = take(data(count=1, first=21), b)
        c2 = c.clone()
        c2.set_input(DR, 2025, [0.95, 0.05, 0.5])
        c.subsample(n=3, seed=0, time_period=2026)
        return el(b), el(b.baseline), el(c2), el(c)
    look("a to b to c, then a new draw", chain)

    def undone():
        r, d = one(False, OFF, adult={"employment_income": {2026: 100}}), one(True, adult=work)
        r.get_branch("k")
        pay = v(r, "employment_income"), v(r, "universal_credit")
        before = r.__dict__.copy()
        def bad(self):
            raise RuntimeError("late")
        with monkeypatch.context() as m:
            m.setattr(Simulation, "_bind_to_tax_benefit_system", bad)
            try:
                take(r, d)
                return "no error"
            except RuntimeError:
                pass
        r_same = r.__dict__.keys() == before.keys() and all(r.__dict__[k] is before[k] for k in before)
        r.reset_calculations()
        return r_same, pay, (v(r, "employment_income"), v(r, "universal_credit")), v(r.baseline, "employment_income"), v(d, "employment_income")
    look("late error undone", undone)
    show()
