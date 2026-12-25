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



REFORMS["low"] = {SP + "basic_state_pension.amount": {"2015-01-01.2100-12-31": 100}}
REFORMS["old"] = {SP + "new_state_pension.active": {"2010-01-01.2100-12-31": False}}


@pytest.mark.parametrize("label", ["none", "rate", "low", "zero", "new", "old", "abol", "rise", "neut", "redef"])
def test_c_reform_after_reload(label):
    """The supplied components meet a reform that the exporting simulation lacks."""
    out = []
    r = REFORMS[label]
    out.append(f"{label} anew " + attempt(lambda: show(load(small().to_input_dataframe(), reform=r))))
    for tag, first in (("add", (ADDON,)), ("all", C)):
        for ex in (frame, dic):
            def one():
                x = ex(small(first=first))
                assert all(f"{n}__2024" in x for n in first)
                return show(load(x, reform=r))
            out.append(f"{label} {tag} {ex.__name__} " + attempt(one))
    pytest.fail("\n".join(out), pytrace=False)


@pytest.mark.parametrize("first", [(ADDON,), C])
def test_g_edited(first):
    """A component changed in the export, or in the reloaded simulation."""
    out = []
    names = (*C, OV[0], "carers_allowance")
    for ex in (frame, dic):
        for part, amount in ((ADDON, 1000.0), (ADDON, 0.0), (BASIC, 5000.0)):
            for flag in (False, True):
                def in_frame():
                    x = ex(small(first=first)); x[f"{part}__2024"] = amount
                    if flag and "state_pension_uses_split__2024" in x: x["state_pension_uses_split__2024"] = False
                    return show(load(x), names[3:])
                def in_simulation():
                    m = load(ex(small(first=first))); m.set_input(part, 2024, [amount] * 6)
                    if flag and "state_pension_uses_split" in m.tax_benefit_system.variables: m.set_input("state_pension_uses_split", 2024, [False] * 6)
                    return show(m, names[3:])
                a, b = attempt(in_frame), attempt(in_simulation)
                out.append(f"{len(first)} {ex.__name__} {part[:5]}={amount:.0f}{' flag off' if flag else ''}: {a}" + ("" if a == b else f" BUT set_input {b}"))
    pytest.fail("\n".join(out), pytrace=False)
