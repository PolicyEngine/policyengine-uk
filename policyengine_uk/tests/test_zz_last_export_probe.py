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




A = "gov.dwp.state_pension.age."
MORE = dict(
    none=None, rate200=RATE, rate0=ZERO, rate100={SP + "basic_state_pension.amount": {"2015-01-01.2100-12-31": 100}},
    later={SP + "basic_state_pension.amount": {"2025-01-01.2100-12-31": 200}}, new=NEWRATE, rise=RISE, abol=ABOLISH,
    start={SP + "new_state_pension.active": {"2016-01-01.2030-12-31": False}},
)


def edits_of(base, year, r):
    n = len(raw(base, "age", year))
    pick = r.random(n) < 0.5
    rep = raw(base, "state_pension_reported", year)
    share = raw(base, "state_pension_flat_share", year)
    addon = raw(base, "state_pension_addon_weekly_base", year)
    gender = np.array([str(g) for g in raw(base, "gender", year)])
    return {
        "none": {},
        "report": {"state_pension_reported": np.where(pick, rep * 0.6, rep)},
        "share": {"state_pension_flat_share": np.where(pick, share * 0.5, share)},
        "addon": {"state_pension_addon_weekly_base": np.where(pick, addon + 5, addon)},
        "gender": {"gender": np.where(pick, np.where(gender == "MALE", "FEMALE", "MALE"), gender)},
        "spage": {"is_SP_age": np.where(pick, False, raw(base, "is_SP_age", year))},
        "assessed": {"state_pension_use_assessed_category_d": pick},
        "type": {"state_pension_type": np.where(pick, "NEW", [str(k) for k in raw(base, "state_pension_type", year)])},
        "age": {"months_since_last_birthday": np.full(n, 3.0), "age": np.where(pick & (raw(base, "age", year) >= 66), 60.0, raw(base, "age", year)), "date_of_birth": "drop"},
    }


CARE = (*OV, "carers_allowance", "carer_support_payment")


def one(seed, year, ex, reform, edit, wrong_year=False, first=(ADDON,), years=None):
    years = years or (year, year + 1)
    make = draw(seed, year, 24)
    s = make()
    for y in years:
        for f in first:
            s.calculate(f, y)
    if wrong_year:
        s.calculate("is_SP_age", year - 1)
    x = ex(s)
    if not wrong_year:
        x.attrs[DATA_YEAR_KEY] = year
    r = np.random.default_rng(seed + 99)
    change = edits_of(make(), year, r)[edit]
    def apply(m, drop):
        for n, v in change.items():
            if isinstance(v, str):
                m.delete_arrays(n)
            else:
                m.set_input(n, year, v)
        return m
    got = apply(Microsimulation(dataset=x, reform=MORE[reform]), True)
    off = apply(Microsimulation(dataset=x, reform=MORE[reform]), True)
    if "state_pension_uses_split" in off.tax_benefit_system.variables:
        for y in years:
            off.set_input("state_pension_uses_split", y, np.zeros(24, dtype=bool))
    new = apply(make(MORE[reform]), True)
    worst = (0, None)
    gap = 0
    for y in (year, year + 1, year + 3):
        for n in CARE:
            a, b, c = (raw(q, n, y).astype(float) for q in (got, off, new))
            far = np.abs(a - c) - np.abs(b - c)
            i = int(far.argmax())
            if far[i] > worst[0] + 0.02:
                worst = (round(far[i], 2), (n, y, i, a[i], b[i], c[i]))
            gap = max(gap, np.abs(a - c).max())
    return f"worse than main {worst[0]} {worst[1] or ''} | gap to new {gap:.2f}"


SETS = {
    "reforms24": [(s, 2024, r, "none") for s in (1, 2) for r in MORE],
    "edits24": [(s, 2024, "none", e) for s in (1, 3) for e in ("report", "share", "addon", "gender", "spage", "assessed", "type", "age")],
    "reforms20": [(4, 2020, r, "none") for r in MORE] + [(5, 2016, r, "none") for r in ("none", "rate100")],
    "both": [(6, 2024, r, e) for r in ("rate100", "new", "rise") for e in ("report", "gender", "type")],
}


@pytest.mark.parametrize("ex", [frame, dic])
@pytest.mark.parametrize("which", list(SETS))
def test_never_worse(which, ex):
    out = [f"{ex.__name__} {c}: " + attempt(lambda: one(c[0], c[1], ex, c[2], c[3])) for c in SETS[which]]
    pytest.fail("\n".join(o[:240] for o in out), pytrace=False)


def test_wrong_year():
    out = []
    for seed, year in ((1, 2024), (2, 2024), (4, 2020)):
        for r, e in (("none", "none"), ("rate100", "none"), ("new", "none"), ("none", "report"), ("none", "share")):
            out.append(f"{seed} {year} {r} {e}: " + attempt(lambda: one(seed, year, dic, r, e, wrong_year=True, first=C, years=(year, year + 1, year + 3))))
    pytest.fail("\n".join(o[:240] for o in out), pytrace=False)


def test_many_ways():
    out = []

    def situation():
        person = {
            "age": {2024: 75, 2025: 76}, "gender": {2024: "MALE", 2025: "MALE"},
            "months_since_last_birthday": {2024: 3, 2025: 3},
            "state_pension_reported": {2024: 8320, 2025: 8840},
            "state_pension_flat_share": {2024: 0.5, 2025: 0.4},
            "state_pension_addon_weekly_base": {2024: 75.25, 2025: 170 - 0.4 * 176.45},
            "state_pension_split_type": {2024: "BASIC", 2025: "BASIC"},
            PRE: {2024: 9000, 2025: 9000},
        }
        return Simulation(situation={"people": {"p": person}, "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {2024: "LONDON", 2025: "LONDON"}}}})

    def two_years():
        s = situation()
        text = [show_all(s)]
        for ex in (frame, dic):
            s = situation()
            for y in (2024, 2025):
                s.calculate(ADDON, y)
            for n in ("person_id", "person_benunit_id", "person_household_id", "benunit_id", "household_id"):
                s.set_input(n, 2024, np.array([0]))
                s.set_input(n, 2025, np.array([0]))
            text.append(show_all(Simulation(dataset=ex(s))))
        return " / ".join(text)

    def show_all(s):
        return " ".join(f"{raw(s, n, y)[0]:.2f}" for y in (2024, 2025) for n in (*C, OV[0], "carers_allowance"))

    out.append("situation with two splits: " + attempt(two_years))

    def deleted():
        make = draw(1, 2024, 24)
        s = make(); s.calculate(ADDON, 2024)
        m = Microsimulation(dataset=frame(s))
        for n in C:
            m.delete_arrays(n)
        return max(float(np.abs(raw(m, n, 2024) - raw(make(), n, 2024)).max()) for n in SHOW)
    out.append("all components deleted: " + str(attempt(deleted)))

    def timing():
        make = draw(1, 2024, 24)
        s = make(); s.calculate(ADDON, 2024)
        m = Microsimulation(dataset=frame(s))
        t = time.time(); raw(m, OV[0], 2024)
        return f"{time.time() - t:.2f} s"
    out.append("first overlap after a reload: " + attempt(timing))

    def everything():
        make = draw(3, 2024, 24)
        s = make(); s.calculate(ADDON, 2024)
        m = Microsimulation(dataset=frame(s))
        fresh = make()
        bad = []
        for n, v in sorted(m.tax_benefit_system.variables.items()):
            if v.definition_period != YEAR or time.time() - START > 800:
                continue
            try:
                a, b = raw(fresh, n, 2024), raw(m, n, 2024)
                if a.dtype.kind in "fiub" and float(np.abs(a.astype(float) - b.astype(float)).max()) > 0.05:
                    bad.append(n)
            except Exception as e:
                bad.append(n + ":" + type(e).__name__)
        return f"{len(bad)} {bad[:25]}"
    out.append("every yearly variable, reload against new: " + attempt(everything))
    pytest.fail("\n".join(o[:1500] for o in out), pytrace=False)


@pytest.mark.parametrize("year", [2016, 2020, 2024])
def test_no_export(year):
    out = []
    for r in ("none", "rate100", "new", "start"):
        def go():
            s = draw(7, year)(MORE[r])
            text = digest(s, (year, year + 1, year + 3))
            s.set_input(ADDON, year, np.full(40, 1000.0))
            return text + " " + digest(s, (year, year + 1))
        out.append(f"{year} {r} " + attempt(go))
    pytest.fail("\n".join(out), pytrace=False)
