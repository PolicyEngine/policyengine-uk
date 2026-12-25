import hashlib
import time
import warnings

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.input_dataframe import DATA_YEAR_KEY
from policyengine_uk.model_api import YEAR, Person, Variable
from policyengine_uk.system import system

warnings.simplefilter("ignore")
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
BASIC, NEW, ADDON = C = (
    "basic_state_pension",
    "new_state_pension",
    "additional_state_pension",
)
OV = ("overlapping_state_pension", "carer_support_payment_overlapping_state_pension")
SHOW = (*C, "state_pension", *OV, "carers_allowance", "carer_support_payment")
WIDE = (*SHOW, "pension_credit", "income_tax", "household_net_income")
PRE = "carers_allowance_pre_overlap"
SP = "gov.dwp.state_pension."
RATE = {SP + "basic_state_pension.amount": {"2015-01-01.2100-12-31": 200}}
NEWRATE = {SP + "new_state_pension.amount": {"2016-01-01.2100-12-31": 150}}
ZERO = {SP + "basic_state_pension.amount": {"2015-01-01.2100-12-31": 0}}
ABOLISH = {"gov.contrib.abolish_state_pension": True}
RISE = {"gov.contrib.cec.state_pension_increase": 0.1}
CUT = {"gov.abolitions.additional_state_pension": True}


class Neutral(Reform):
    def apply(self):
        self.neutralize_variable(ADDON)


class Redefined(Reform):
    def apply(self):
        class additional_state_pension(Variable):
            value_type = float
            entity = Person
            definition_period = YEAR

            def formula(person, period, parameters):
                return person("employment_income", period) * 0 + 1000

        self.update_variable(additional_state_pension)


REFORMS = dict(
    none=None, rate=RATE, new=NEWRATE, zero=ZERO, abol=ABOLISH, rise=RISE, cut=CUT,
    neut=Neutral, redef=Redefined,
)
REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST"]


def full(kind, year):
    p = system.parameters.gov.dwp.state_pension
    if kind == "NONE" or (kind == "NEW" and year < 2016):
        return 0.0
    leaf = p.basic_state_pension if kind == "BASIC" else p.new_state_pension
    return float(leaf.amount(year))


def draw(seed, year, n=40):
    """Singles and couples, one or two families a home, in all four nations."""
    r = np.random.default_rng(seed)
    age = r.choice([30, 60, 66, 67, 70, 75, 79, 80, 81, 85, 95], n)
    male = r.random(n) < 0.5
    benunit = np.arange(n) // 2 if seed % 2 else np.arange(n)
    home = benunit // 2 if seed % 3 == 0 else benunit
    people = pd.DataFrame(dict(
        person_id=np.arange(n), person_benunit_id=benunit, person_household_id=home,
        age=age, gender=np.where(male, "MALE", "FEMALE"), months_since_last_birthday=3,
        employment_income=r.choice([0.0, 5000.0, 30000.0], n),
        private_pension_income=r.choice([0.0, 4000.0], n),
    ))
    def build(extra):
        return UKSingleYearDataset(
            person=people.assign(**extra),
            benunit=pd.DataFrame(dict(benunit_id=np.unique(benunit))),
            household=pd.DataFrame(dict(
                household_id=np.unique(home), household_weight=1.0 + np.unique(home) % 3,
                region=r.choice(REGIONS, len(np.unique(home))), tenure_type="OWNED_OUTRIGHT",
                rent=0.0, council_tax=1200.0)),
            fiscal_year=year)
    state = r.bit_generator.state
    first = Simulation(dataset=UKMultiYearDataset(datasets=[build({})]))
    kind = np.array([str(k) for k in first.calculate("state_pension_type", year, decode_enums=True)])
    r.bit_generator.state = state
    rate = np.array([full(k, year) for k in kind])
    weekly = np.array([r.choice([0, 0.25, 0.3, 60, 160, q, q + 0.01, max(q - 0.01, 0), q + 30.5, 300]) for q in rate])
    weekly = np.where(age < 60, 0, weekly)
    net = np.where((kind == "BASIC") & (age >= 80) & (weekly > 0), np.maximum(weekly - 0.25, 0), weekly)
    share = np.where(rate > 0, r.choice([0, 0.3, 0.75, 1], n) * np.minimum(net, rate) / np.where(rate > 0, rate, 1), 0)
    keep = r.random(n) < 0.8
    split = {
        "state_pension_flat_share": np.where(keep, share, 0),
        "state_pension_addon_weekly_base": np.where(keep, net - share * rate, 0),
        "state_pension_split_type": np.where(keep, kind, "NOT_SUPPLIED"),
    }
    award = r.choice([0.0, 100.0, 4000.0, 9000.0], n)
    def simulation(reform=None, with_split=True, cls=Microsimulation, extra=None):
        d = {"state_pension_reported": weekly * 52, **(split if with_split else {}), **(extra or {})}
        r.bit_generator.state = state
        s = cls(dataset=UKMultiYearDataset(datasets=[build(d)]), reform=reform)
        s.drop_computed_arrays()
        for y in (year, year + 1, year + 3):
            s.set_input(PRE, y, award)
            s.set_input("carer_support_payment_pre_overlap", y, award[::-1])
        return s
    return simulation


def raw(s, n, y):
    return np.asarray(s.calculate(n, y))


def digest(s, years, names=WIDE):
    h = hashlib.sha1()
    total = 0
    for y in years:
        for n in names:
            a = raw(s, n, y)
            h.update(a.tobytes())
            total += float(np.abs(a).sum()) if n in SHOW else 0
    return f"{h.hexdigest()[:7]}/{total:.0f}"


START = time.time()


def attempt(f):
    if time.time() - START > 950:
        return "not run"
    try:
        return f()
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:110]}"


def frame(s):
    return s.to_input_dataframe(include_computed_variables=True)


def dic(s):
    d = s.to_input_dict(include_computed_variables=True)
    return pd.DataFrame({f"{n}__{w}": a for n, p in d.items() for w, a in p.items()})



PEOPLE = [  # age, weekly report, share, add-on, type
    (75, 160, 0.5, 75.25, "BASIC"), (85, 200.25, 0.75, 72.875, "BASIC"), (75, 200, 0.75, 72.875, "BASIC"),
    (70, 240, 0.8, 240 - 0.8 * 221.2, "NEW"), (75, 200, 0, 0, "NOT_SUPPLIED"), (40, 0, 0, 0, "NONE"),
]


def small(reform=None, split=True, cls=Microsimulation, award=9000.0, extra=None, year=2024, first=()):
    n = len(PEOPLE)
    age, weekly, share, addon, kind = zip(*PEOPLE)
    home = np.arange(n) // 2
    person = pd.DataFrame(dict(
        person_id=np.arange(n), person_benunit_id=home, person_household_id=home, age=age, gender="MALE",
        months_since_last_birthday=3, state_pension_reported=np.array(weekly) * 52.0))
    if split:
        person = person.assign(state_pension_flat_share=share, state_pension_addon_weekly_base=addon, state_pension_split_type=kind)
    person = person.assign(**(extra or {}))
    d = UKSingleYearDataset(
        person=person, benunit=pd.DataFrame(dict(benunit_id=np.unique(home))),
        household=pd.DataFrame(dict(household_id=np.unique(home), household_weight=1.0, region=["SCOTLAND", "NORTHERN_IRELAND", "WALES"], tenure_type="OWNED_OUTRIGHT", rent=0.0, council_tax=0.0)),
        fiscal_year=year)
    s = cls(dataset=UKMultiYearDataset(datasets=[d]), reform=reform)
    s.drop_computed_arrays()
    if award:
        s.set_input(PRE, year, [award] * n)
    for f in first:
        s.calculate(f, year)
    return s


def show(s, names=("state_pension", OV[0], "carers_allowance"), y=2024):
    return " | ".join(" ".join(f"{q:.0f}" for q in raw(s, n, y)) for n in names)


def load(x, year=2024, **k):
    x.attrs[DATA_YEAR_KEY] = year
    return Microsimulation(dataset=x, **k)


def test_c_reform_after_reload():
    out = ["original " + show(small())]
    for label in ("rate", "zero", "new", "abol", "rise", "cut", "neut", "redef"):
        out.append(f"{label} anew " + attempt(lambda: show(load(small().to_input_dataframe(), reform=REFORMS[label]))))
        for tag, first in (("add", (ADDON,)), ("all", C)):
            for ex in (frame, dic):
                def one():
                    s = small(first=first)
                    s.set_input(PRE, 2024, [9000.0] * 6)
                    return show(load(ex(s), reform=REFORMS[label]))
                out.append(f"{label} {tag} {ex.__name__} " + attempt(one))
    pytest.fail("\n".join(out), pytrace=False)


def test_d_early_and_late():
    out, t0 = [], time.time()
    for data in (2024, 2012, 2015, 2016):
        d = UKSingleYearDataset(
            person=pd.DataFrame(dict(person_id=[0], person_benunit_id=[0], person_household_id=[0], age=[75], gender=["MALE"], months_since_last_birthday=3, state_pension_reported=[5200.0])),
            benunit=pd.DataFrame(dict(benunit_id=[0])),
            household=pd.DataFrame(dict(household_id=[0], household_weight=1.0, region="LONDON", tenure_type="OWNED_OUTRIGHT", rent=0.0, council_tax=0.0)), fiscal_year=data)
        try:
            base = Simulation(dataset=UKMultiYearDataset(datasets=[d]))
        except Exception as e:
            out.append(f"{data} cannot be built: {type(e).__name__} {str(e)[:100]}"); continue
        for supplied in (BASIC, ADDON):
            for kind in (None, "NEW"):
                got = []
                for ex in (frame, dic):
                    row = ""
                    for year in (1995, 2005, 2010, 2013, 2015, 2016, 2050, 2100):
                        if time.time() - t0 > 700:
                            row += "?"; continue
                        try:
                            s = base.clone()
                            s.set_input(supplied, year, [100.0])
                            if kind:
                                s.set_input("state_pension_type", year, np.array([kind]))
                            x = ex(s)
                            row += str(sum(f"{c}__{year}" in x for c in C))
                        except Exception as e:
                            row += {"ParameterNotFoundError": "P", "TypeError": "T", "ValueError": "V"}.get(type(e).__name__, type(e).__name__)
                    got.append(row)
                out.append(f"{data} {supplied[:5]} {kind}: " + " ".join(got))
    out.append(f"{time.time() - t0:.0f} s")
    from policyengine_uk.system import system as y
    for name in ("basic_state_pension", "new_state_pension"):
        def has(q):
            return hasattr(getattr(y.parameters(q).gov.dwp.state_pension, name), "amount")
        out.append(f"{name} missing in {[q for q in range(2000, 2030) if not has(q)]}")
    pytest.fail("\n".join(out), pytrace=False)


def stored(s):
    return {n: set(map(str, s.get_holder(n).get_known_branch_periods())) for n in s.tax_benefit_system.variables}


def test_e_states():
    out = []
    say = lambda label, f: out.append(f"{label}: {attempt(f)}")
    for ex in (frame, dic):
        t = ex.__name__
        def bad_split(**extra):
            def f():
                s = small(extra=extra); s.set_input(NEW, 2024, [0.0] * 6); return show(load(ex(s)))
            return f
        say(f"{t} share 2, new supplied", bad_split(state_pension_flat_share=2.0))
        say(f"{t} addon -9, new supplied", bad_split(state_pension_addon_weekly_base=-9.0))
        say(f"{t} report nan", bad_split(state_pension_reported=np.nan))
        def no_part():
            s = small(); s.delete_arrays("state_pension_flat_share", 2024); s.set_input(ADDON, 2024, [10.0] * 6); return show(load(ex(s)))
        say(f"{t} no share", no_part)
        def other_year():
            s = small(extra=dict(state_pension_flat_share=2.0)); s.set_input(ADDON, 2026, [10.0] * 6); return show(load(ex(s)), y=2026)
        say(f"{t} bad split, 2026 supplied", other_year)
        def readonly():
            s = small(first=(ADDON,)); s.make_read_only(); return show(load(ex(s)))
        say(f"{t} read only", readonly)
        def traced():
            s = small(first=(ADDON,)); s.trace = True; return show(load(ex(s)))
        say(f"{t} trace", traced)
        def own_system():
            s = small(first=(ADDON,)); b = s.get_branch("x", clone_system=True); b.set_input("employment_income", 2024, [100.0] * 6); return show(load(ex(b)))
        say(f"{t} branch, own system", own_system)
        def reform_store():
            s = small(reform=RATE, first=(ADDON, "household_net_income")); ex(s); b = s.baseline
            p, q = stored(s), stored(b); ex(s); p2, q2 = stored(s), stored(b)
            return [n for n in p if p[n] != p2[n]], [n for n in q if q[n] != q2[n]], show(load(ex(s), reform=RATE))
        say(f"{t} stored, reform", reform_store)
        def lsr():
            r = {"gov.simulation.labour_supply_responses.substitution_elasticity": 0.25}
            s = small(reform={**RATE, **r}, first=(ADDON, "household_net_income")); return len(s.branches), show(load(ex(s), reform={**RATE, **r}))
        say(f"{t} labour response", lsr)
        for name, change in (("addon 1000", lambda m: m.set_input(ADDON, 2024, [1000.0] * 6)), ("report 100", lambda m: m.set_input("state_pension_reported", 2024, [5200.0] * 6)),
                             ("delete parts", lambda m: [m.delete_arrays(c, 2024) for c in C]), ("reset", lambda m: m.reset_calculations()), ("age 30", lambda m: m.set_input("age", 2024, [30] * 6))):
            def hand():
                m = load(ex(small(first=(ADDON,)))); m.calculate("carers_allowance", 2024); change(m); return show(m)
            say(f"{t} reload then {name}", hand)
        def catd():
            n = 6; s = small(year=2026, extra=dict(state_pension_use_assessed_category_d=[True, False] * 3, state_pension_flat_share=0.0, state_pension_addon_weekly_base=0.0, state_pension_split_type="NOT_SUPPLIED"), first=(NEW,)); return show(s, y=2026), show(load(ex(s), 2026), y=2026)
        say(f"{t} category D 2026", catd)
        def undeclared(first, at):
            def f():
                s = small(); s.calculate("is_SP_age", 2022); [s.calculate(c, at) for c in first]
                x = ex(s); m = Microsimulation(dataset=x); return min(m.dataset.years), show(s, y=at), show(m, y=at)
            return f
        say(f"{t} undeclared 2024 one", undeclared((ADDON,), 2024)); say(f"{t} undeclared 2024 all", undeclared(C, 2024)); say(f"{t} undeclared 2027 all", undeclared(C, 2027))
    pytest.fail("\n".join(out), pytrace=False)


def test_f_plain():
    """Exports without a component, default exports and a situation: same on both."""
    out = []
    def h(x):
        c = {f"{n}__{w}": a for n, p in x.items() for w, a in p.items()} if isinstance(x, dict) else {k: x[k].tolist() for k in x}
        return f"{len(c)}/{hashlib.sha1(repr(sorted(c.items())).encode()).hexdigest()[:7]}"
    for split in (True, False):
        for first in ((), ("income_tax",), (ADDON,)):
            s = small(split=split, first=first)
            out.append(f"{split} {first} default frame {h(s.to_input_dataframe())} dict {h(s.to_input_dict())}")
            if first != (ADDON,):
                out.append(f"   computed frame {h(s.to_input_dataframe(include_computed_variables=True))} dict {h(s.to_input_dict(True))}")
    for region in ("SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON"):
        def f():
            y = 2024
            s = Simulation(situation=dict(
                people=dict(a=dict(age={y: 75}, gender={y: "MALE"}, state_pension_reported={y: 8320}, state_pension_flat_share={y: 0.5}, state_pension_addon_weekly_base={y: 75.25}, state_pension_split_type={y: "BASIC"}, carers_allowance_pre_overlap={y: 9000}),
                            b=dict(age={y: 70}, gender={y: "FEMALE"}, state_pension_reported={y: 11000}, state_pension_flat_share={y: 0}, state_pension_addon_weekly_base={y: 0})),
                benunits=dict(f=dict(members=["a", "b"])), households=dict(h=dict(members=["a", "b"], region={y: region}))))
            s.calculate(ADDON, y)
            for n, w in (("person_id", [0, 1]), ("person_benunit_id", [0, 0]), ("person_household_id", [0, 0])):
                s.set_input(n, y, w)
            names = ("state_pension", OV[0], "carers_allowance")
            return " / ".join([show(s, names)] + [show(Simulation(dataset=ex(s)), names) for ex in (frame, dic)])
        out.append(f"{region} {attempt(f)}")
    pytest.fail("\n".join(out), pytrace=False)
