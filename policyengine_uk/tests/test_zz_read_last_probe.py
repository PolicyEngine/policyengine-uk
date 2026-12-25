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


def attempt(f):
    try:
        return f()
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:110]}"


def frame(s):
    return s.to_input_dataframe(include_computed_variables=True)


def dic(s):
    d = s.to_input_dict(include_computed_variables=True)
    return pd.DataFrame({f"{n}__{w}": a for n, p in d.items() for w, a in p.items()})


@pytest.mark.parametrize("year", [2016, 2020, 2024])
def test_a_no_export(year):
    """Digests to compare between main and the change: no export here."""
    out = []
    years = (year, year + 1, year + 3)
    t0 = time.time()
    for seed in (1, 2, 3):
        if time.time() - t0 > 260:
            break
        make = draw(seed * 10 + year, year)
        for label, reform in REFORMS.items():
            row = []
            for split in (True, False):
                row.append(attempt(lambda: digest(make(reform, split), years)))
            out.append(f"{year}/{seed}/{label} " + " ".join(row))
        def edits():
            s = make()
            got = [digest(s, years, SHOW)]
            s.set_input(ADDON, year, np.full(40, 500.0)); got.append(digest(s, years, SHOW))
            s.delete_arrays(ADDON, year); got.append(digest(s, years, SHOW))
            s.set_input("state_pension_reported", year, np.full(40, 5200.0)); got.append(digest(s, years, SHOW))
            s.delete_arrays("state_pension_flat_share", year); s.delete_arrays("state_pension_addon_weekly_base", year); got.append(digest(s, years, SHOW))
            b = s.get_branch("b"); b.set_input(NEW, year + 1, np.full(40, 700.0)); got.append(digest(b, years, SHOW)); got.append(digest(s, years, SHOW))
            s.set_input("age", year, np.full(40, 85.0)); got.append(digest(s, years, SHOW))
            return " ".join(got)
        out.append(f"{year}/{seed} edits " + attempt(edits))
        def applied():
            s = make(); a = digest(s, years, SHOW); s.apply_reform(Redefined); return a + " " + digest(s, years, SHOW)
        out.append(f"{year}/{seed} apply " + attempt(applied))
    pytest.fail("\n".join(out), pytrace=False)


@pytest.mark.parametrize("year", [2016, 2020, 2024])
def test_b_round_trip(year):
    """The largest gap between a simulation and its reload, same policy."""
    t0 = time.time()
    worst, errors, n = {}, {}, 0
    years = (year - 1, year, year + 1, year + 3) if year > 2016 else (year, year + 1, year + 3)
    for seed in (1, 2, 3):
        make = draw(seed * 10 + year, year)
        for label in ("none", "cut", "rate", "abol", "neut", "rise", "redef"):
            for split in (True, False):
                for first, at in (((ADDON,), (year,)), ((BASIC,), (year, year + 1)), (("carers_allowance",), (year + 3,)), (C, (year,))):
                    if label not in ("none", "rate") and first != (ADDON,):
                        continue
                    for ex in (frame, dic):
                        if time.time() - t0 > 420:
                            continue
                        key = f"{ex.__name__}/{label}/{'split' if split else 'plain'}"
                        try:
                            s = make(REFORMS[label], split)
                            for a in first:
                                for y in at:
                                    s.calculate(a, y)
                            x = ex(s)
                            x.attrs[DATA_YEAR_KEY] = year
                            m = Microsimulation(dataset=x, reform=REFORMS[label])
                            n += 1
                            for y in years:
                                for v in SHOW:
                                    gap = np.abs(raw(s, v, y) - raw(m, v, y))
                                    if gap.max() > 0.02:
                                        w = worst.setdefault(key, {})
                                        w[v] = max(w.get(v, 0), round(float(gap.max()), 2))
                        except Exception as e:
                            errors[f"{key} {type(e).__name__} {str(e)[:90]}"] = errors.get(f"{key} {type(e).__name__} {str(e)[:90]}", 0) + 1
    out = [f"{year}: {n} round trips in {time.time() - t0:.0f} s to seed {seed}; worst gaps:"] + [f"{k}: " + " ".join(f"{a[:14]}={b}" for a, b in v.items()) for k, v in worst.items()] + [f"{b}x {a}" for a, b in list(errors.items())[:8]]
    pytest.fail("\n".join(out), pytrace=False)
