"""Throwaway reader's test: prints tables. Made-up households only."""

import hashlib
import itertools
import random
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.system import system

P = "school_travel_"
HERE = P + "eligibility_status" in system.variables
need = pytest.mark.skipif(not HERE, reason="branch only")
FACTS = {
    "assessment_date": "2026-06-15",
    "verified_date_of_birth": "2014-01-15",
    "assessment_territory": "ENGLAND",
    "assessment_context": "REGISTERED_SINGLE_NEW_ASSESSMENT",
    "compulsory_school_age": "YES",
    "qualifying_school": "YES",
    "nearer_school_arrangements": "YES",
    "suitable_boarding_arrangements": "NO",
    "walking_distance": 2.5,
    "road_distance": 5.0,
    "nearer_suitable_school_count": 2.0,
    "mobility_assessment": "ABLE_TO_WALK",
    "route_safety": "SAFE_ACCOMPANIED_ROUTE",
    "financial_basis": "TARGETED_FSM_512ZB4",
    "religion_or_belief_preference": "NO",
    "nearer_suitable_belief_school": "NO",
}
LETTER = {
    "ELIGIBLE_IN_SUPPORTED_COMPONENT": "Y",
    "NOT_ELIGIBLE_IN_SUPPORTED_COMPONENT": "N",
    "INVALID_FACTS": "I",
    "UNSUPPORTED_CONTEXT": "C",
    "UNSUPPORTED_DATE": "D",
    "MISSING_FACTS": "M",
}


def show(lines):
    pytest.fail("\n".join("E  " + x[:900] for x in lines), pytrace=False)


def digest(array):
    array = np.asarray(array)
    raw = (
        array.tobytes()
        if array.dtype.kind in "biufM"
        else "|".join(map(str, array.tolist())).encode()
    )
    return hashlib.sha256(str(array.dtype.kind).encode() + raw).hexdigest()


REGIONS = "LONDON SOUTH_EAST NORTH_EAST WALES SCOTLAND NORTHERN_IRELAND".split()
PAY = [0, 0, 5_000, 7_400, 9_100, 12_570, 16_190, 25_000, 50_270, 60_000, 80_000]
PAY += [100_000, 125_140, 260_000]


def homes(year, facts, seed=8):
    r = random.Random(seed)
    s = {"people": {}, "benunits": {}, "households": {}}
    for h in range(48):
        members = []
        for b in range(r.choice([1, 1, 1, 2])):
            unit = []
            for a in range(r.choice([1, 2])):
                n = f"h{h}b{b}a{a}"
                s["people"][n] = {
                    "age": {year: r.choice([17, 18, 24, 25, 35, 45, 66, 67, 80])},
                    "employment_income": {year: r.choice(PAY)},
                    "self_employment_income": {year: r.choice([0, 0, -3_000, 8_000])},
                    "savings_interest_income": {year: r.choice([0, 0, 500, 6_000])},
                    "private_pension_income": {year: r.choice([0, 0, 11_000])},
                    "dividend_income": {year: r.choice([0, 0, 500, 40_000])},
                }
                unit.append(n)
            for c in range(r.choice([0, 1, 2, 3])):
                n = f"h{h}b{b}c{c}"
                s["people"][n] = {"age": {year: r.choice([0, 1, 2, 4, 5, 8, 11, 15])}}
                if facts:
                    s["people"][n] |= {P + k: {2026: v} for k, v in FACTS.items()}
                unit.append(n)
            s["benunits"][f"h{h}b{b}"] = {
                "members": unit,
                "would_claim_uc": {year: r.random() < 0.7},
            }
            members += unit
        s["households"][f"h{h}"] = {
            "members": members,
            "region": {year: REGIONS[h % 6]},
            "tenure_type": {
                year: r.choice(
                    ["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"]
                )
            },
            "rent": {year: r.choice([0, 6_000, 12_000])},
            "council_tax": {year: r.choice([0, 900, 2_400])},
        }
    return s


REFORM = {
    "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
        "2015-01-01.2040-12-31": 10_000
    }
}


@pytest.mark.parametrize("reform", [None, REFORM], ids=["law", "reform"])
@pytest.mark.parametrize("year", [2015, 2017, 2020, 2023, 2025, 2026, 2027, 2030])
def test_same(year, reform):
    if reform and year not in (2015, 2023, 2026):
        pytest.skip()
    names = sorted(n for n in system.variables if not n.startswith(P))
    lines = []
    for facts in [False, True] if HERE and year in (2025, 2026, 2027) else [False]:
        kwargs = {"reform": reform} if reform else {}
        sim = Simulation(situation=homes(year, facts), **kwargs)
        chunks = [hashlib.sha256() for _ in range(8)]
        errors = 0
        for i, name in enumerate(names):
            try:
                found = digest(sim.calculate(name, year))
            except Exception as e:
                found = type(e).__name__
                errors += 1
            chunks[i * 8 // len(names)].update((name + found).encode())
        total = float(np.sum(sim.calculate("household_net_income", year)))
        lines.append(
            f"SAME {year} {'reform' if reform else 'law'} facts={int(facts)} "
            f"n={len(names)} err={errors} hni={total!r} "
            + " ".join(c.hexdigest()[:6] for c in chunks)
        )
    show(lines)


def table_dataset(year, positions, **person):
    r = random.Random(3)
    n = 60
    enc = {
        k: {m.name: m.index for m in system.variables[k].possible_values}
        for k in ("gender", "region", "tenure_type", "council_tax_band")
    }

    def choice(k, options):
        out = [r.choice(options) for _ in range(n)]
        # Council tax uprating reads region names only, on main too.
        return [enc[k][o] for o in out] if positions and k != "region" else out

    ids = list(range(1, n + 1))
    people = {
        "person_id": ids,
        "person_benunit_id": ids,
        "person_household_id": ids,
        "age": [r.choice([18, 30, 50, 66, 80]) for _ in ids],
        "gender": choice("gender", ["MALE", "FEMALE"]),
        "employment_income": [float(r.choice(PAY)) for _ in ids],
        "self_employment_income": [r.choice([0.0, -500.0, 7e3]) for _ in ids],
    } | person
    house = {
        "household_id": ids,
        "household_weight": [1.0 + i % 3 for i in ids],
        "region": choice("region", REGIONS),
        "tenure_type": choice("tenure_type", ["RENT_PRIVATELY", "OWNED_OUTRIGHT"]),
        "council_tax_band": choice("council_tax_band", ["A", "D", "H"]),
        "rent": [r.choice([0.0, 9e3]) for _ in ids],
        "council_tax": [r.choice([0.0, 1500.0]) for _ in ids],
    }
    return UKSingleYearDataset(
        person=pd.DataFrame(people),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(house),
        fiscal_year=year,
    )


def table_digest(sim):
    h = hashlib.sha256()
    for year in sim.dataset.years:
        d = sim.dataset[year]
        for name in d.table_names:
            t = getattr(d, "_" + name)
            for c in sorted(t.columns):
                if not c.startswith(P):
                    h.update(f"{year}{c}{t[c].dtype}{digest(t[c].to_numpy())}".encode())
    return h.hexdigest()[:10]


def test_datasets():
    lines = []
    outs = "household_net_income income_tax gender region tenure_type council_tax_band"
    for positions in (False, True):
        sim = Microsimulation(dataset=table_dataset(2025, positions))
        vals = [
            digest(np.asarray(sim.calculate(v, y)))[:6]
            for v in outs.split()
            for y in (2025, 2026, 2029)
        ]
        lines.append(f"DATA pos={positions} tables={table_digest(sim)} {' '.join(vals)}")
    for bad in (-1, 1, 2, 99, "0", "male", 0.0, None):
        d = table_dataset(2025, False)
        col = d.person["gender"].tolist()
        d.person["gender"] = [bad] * len(col) if bad is not None else [None] * len(col)
        try:
            sim = Microsimulation(dataset=d)
            got = "loads"
            for v in ("gender", "household_net_income", "state_pension_age"):
                try:
                    a = np.asarray(sim.calculate(v, 2025))
                    got += f" {v}={a[0]}/{digest(a)[:6]}"
                except Exception as e:
                    got += f" {v}:{type(e).__name__}:{str(e)[:50]}"
        except Exception as e:
            got = f"load {type(e).__name__}: {str(e)[:90]}"
        lines.append(f"GENDER {bad!r}: {got}")
    # Setters of other inputs.
    sim = Simulation(situation=homes(2026, False))
    for name, value in (
        ("employment_income", True),
        ("gender", 0.0),
        ("gender", -1),
        ("region", "WALES"),
        ("region", 99),
    ):
        count = len(sim.calculate(name, 2026))
        for shape in ("list", "array", "series"):
            v = [value] * count
            v = {"list": v, "array": np.array(v), "series": pd.Series(v)}[shape]
            try:
                sim.set_input(name, 2026, v)
                a = np.asarray(sim.calculate(name, 2026))
                lines.append(f"SET {name} {value!r} {shape}: {a[0]} {digest(a)[:6]}")
            except Exception as e:
                lines.append(f"SET {name} {value!r} {shape}: {type(e).__name__}")
    show(lines)


# ---- the entered values ----------------------------------------------------


def one(facts, **kw):
    return Simulation(
        situation={
            "people": {"c": {P + k: {2026: v} for k, v in facts.items()}},
            "benunits": {"b": {"members": ["c"]}},
            "households": {"h": {"members": ["c"]}},
        },
        **kw,
    )


def status(sim, year=2026):
    return "".join(LETTER[s] for s in np.asarray(sim.calculate(P + "eligibility_status", year)))


def small(**facts):
    person = {
        "person_id": [1],
        "person_benunit_id": [1],
        "person_household_id": [1],
        "age": [12],
    }
    d = UKSingleYearDataset(
        person=pd.DataFrame(person),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["LONDON"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "rent": [0.0],
                "council_tax": [0.0],
            }
        ),
        fiscal_year=2026,
    )
    for k, v in facts.items():
        d.person[P + k] = v if isinstance(v, pd.Series) else [v]
    return d


CHOICE = [
    "TARGETED_FSM_512ZB4", np.str_("TARGETED_FSM_512ZB4"), b"TARGETED_FSM_512ZB4",
    "MAX_WTC_ONLY", "UNKNOWN", "targeted_fsm_512zb4", "", "0", 0, 1, 2, 3, 4, -1, 65536,
    *(t(0) for t in (np.int8, np.int16, np.int32, np.int64, np.uint8, np.uint16, np.uint32, np.uint64)),
    np.uint64(2**63), 10**30, 0.0, np.float64(0), np.float32(1), 0.5, 1e30, float("nan"), float("inf"),
    True, False, np.True_, None, pd.NA, pd.NaT, date(2026, 6, 15), 1 + 0j, [0], (0,), {}, np.array(0),
]
DATES = [
    "2026-06-15", np.str_("2026-06-15"), b"2026-06-15", "2026-06-15T00:00:00", "2026-06-15 00:00",
    "2026-06-15T00:00:00.000000", "2026-06-15T00:00:01", "2026-06-15Z", "2026-06", "2026", "20260615",
    "2026-W25-1", "15/06/2026", "2026-6-15", "2026-02-29", "today", "now", "", "NaT", "nan", "0001-01-01",
    "0000-01-01", "\u0662026-06-15", "2026-06-15\n", date(2026, 6, 15), datetime(2026, 6, 15), datetime(2026, 6, 15, 1),
    pd.Timestamp("2026-06-15"), pd.Timestamp("2026-06-15", tz="UTC"), pd.Timestamp("2026-06-15 00:00:00.000000001"),
    np.datetime64("2026-06-15"), np.datetime64("2026-06-15", "ns"), np.datetime64("2026-06-15T00:00:01"),
    np.datetime64("2026-06"), np.datetime64("NaT"), pd.NaT, pd.NA, None, float("nan"), date(1, 1, 1), datetime(1, 1, 1),
    20619, 20619.0, 0, True, np.int64(20260615), pd.Period("2026-06-15"), ["2026-06-15"], "2027-01-01", "2025-12-31",
]
MEASURE = [
    2.5, "2.5", np.str_("2.5"), b"2.5", " 2.5 ", "2,5", "1+1.5", "2.5 miles", "", 2, np.int8(2), np.int64(3), np.uint8(3),
    np.uint64(3), np.float16(2.5), np.float32(2.5), np.float64(2.5), np.longdouble(2.5), 0, -0.0, -1, -1.0, -0.5, -2,
    1e308, 10**400, 2.0000001, np.nextafter(2, 3), float("nan"), float("inf"), -float("inf"), "inf", "nan", None, pd.NA, pd.NaT,
    True, np.False_, 1j, date(2026, 6, 15), np.datetime64("2026-06-15"), np.timedelta64(2), [2.5], np.array(2.5),
]


def cell(make, value):
    try:
        return status(make(value))
    except Exception as e:
        name = type(e).__name__
        named = "" if P in str(e) else "?"
        return {"ValueError": "e", "SituationParsingError": "e"}.get(name, name) + named


FRAME = {}


def frame_route(field):
    def make(v):
        if not FRAME:
            FRAME["f"] = Microsimulation(dataset=small(**FACTS)).to_input_dataframe()
        f = FRAME["f"].copy()
        f[f"{P}{field}__2026"] = [v]
        return Simulation(dataset=f)

    return make


def frame_object(field):
    def make(v):
        frame_route(field)("2026-06-15" if "date" in field else 0)
        f = FRAME["f"].copy()
        column = np.empty(1, dtype=object)
        column[0] = v
        f[f"{P}{field}__2026"] = pd.Series(column, dtype=object)
        return Simulation(dataset=f)

    return make


def setter(field, wrap):
    def make(v):
        sim = one(FACTS)
        sim.set_input(P + field, 2026, wrap(v))
        return sim

    return make


def as_object(v):
    out = np.empty(1, dtype=object)
    out[0] = v
    return out


@need
@pytest.mark.parametrize(
    "field, values",
    [
        ("financial_basis", CHOICE),
        ("assessment_date", DATES),
        ("walking_distance", MEASURE),
    ],
    ids=["choice", "date", "measure"],
)
def test_values(field, values):
    # house | set list | set scalar | set object array | set native array | frame | frame object | dataset
    routes = [
        lambda v: one(FACTS | {field: v}),
        setter(field, lambda v: [v]),
        setter(field, lambda v: v),
        setter(field, as_object),
        setter(field, lambda v: np.array([v])),
        frame_route(field),
        frame_object(field),
        lambda v: Microsimulation(dataset=small(**FACTS | {field: v})),
    ]
    cells = []
    for v in values:
        label = f"{type(v).__name__[:9]}:{str(v)[:22]!r}"
        cells.append(label + " " + ",".join(cell(m, v) for m in routes))
    show(
        [
            f"VAL {field[:8]} " + " ## ".join(cells[i : i + 6])
            for i in range(0, len(cells), 6)
        ]
    )


@need
def test_containers_and_copies():
    lines = []
    sim = one(FACTS)
    wd, fb, ad = P + "walking_distance", P + "financial_basis", P + "assessment_date"

    def put(label, name, make):
        s = one(FACTS)
        try:
            s.set_input(name, 2026, make())
            lines.append(f"{label}={status(s)}")
        except Exception as e:
            lines.append(f"{label}={type(e).__name__}:{str(e)[:60]}")

    T = "TARGETED_FSM_512ZB4"
    put("choice categorical", fb, lambda: pd.Series([T], dtype="category"))
    put("choice string dtype", fb, lambda: pd.Series([T], dtype="string"))
    put("choice Int64", fb, lambda: pd.Series([0], dtype="Int64"))
    put("choice int series odd index", fb, lambda: pd.Series([0], index=[7]))
    put("choice Index", fb, lambda: pd.Index([T]))
    put("choice own array", fb, lambda: one(FACTS).get_array(fb, 2026))
    put("choice calculate", fb, lambda: one(FACTS).calculate(fb, 2026))
    put("measure Index", wd, lambda: pd.Index([2.5]))
    put("measure Float64", wd, lambda: pd.Series([2.5], dtype="Float64"))
    put("measure int series", wd, lambda: pd.Series([3]))
    put("measure calculate", wd, lambda: one(FACTS).calculate(wd, 2026))
    put("measure 2d", wd, lambda: np.array([[2.5]]))
    put("measure too many", wd, lambda: [2.5, 2.5])
    put("measure tuple", wd, lambda: (2.5,))
    put("measure generator", wd, lambda: (x for x in [2.5]))
    put("date DatetimeIndex", ad, lambda: pd.DatetimeIndex(["2026-06-15"]))
    put("date series str", ad, lambda: pd.Series(["2026-06-15"]))
    put("date calculate", ad, lambda: one(FACTS).calculate(ad, 2026))
    micro = lambda: Microsimulation(dataset=small(**FACTS))
    for name in (wd, fb, ad):
        s = micro()
        try:
            value = s.calculate(name, 2026)
            s.set_input(name, 2026, value)
            lines.append(f"micro {type(value).__name__} {name[14:]}={status(s)}")
        except Exception as e:
            lines.append(f"micro {type(value).__name__} {name[14:]}={type(e).__name__}:{str(e)[:70]}")
    s = micro()
    v = s.calculate("employment_income", 2026)
    s.set_input("employment_income", 2026, v)
    lines.append(f"micro employment_income {type(v).__name__} ok")
    raise_limit = {
        P_: {"2026-01-01.2026-12-31": 2.4}
        for P_ in ("gov.dfe.school_travel.extended_rights_minimum_walking_distance",)
    }
    lift = {k: {"2026-01-01.2026-12-31": 2.5} for k in raise_limit}
    lines.append("reform 2.4=" + status(one(FACTS, reform=raise_limit)))
    lines.append("reform 2.5=" + status(one(FACTS, reform=lift)))
    odd = {
        "inf": {"walking_distance": float("inf")},
        "nan": {"walking_distance": float("nan")},
        "nan road": {"road_distance": float("nan")},
        "offlist": {"financial_basis": 99},
        "NaT": {"assessment_date": "NaT"},
        "null": {"walking_distance": None},
        "plain": {},
    }
    for label, change in odd.items():
        facts = FACTS | change
        got = []
        for what, make in (
            ("one", lambda: one(facts)),
            ("reform", lambda: one(facts, reform=raise_limit)),
            ("baseline", lambda: one(facts, reform=raise_limit).baseline),
            ("clone", lambda: one(facts).clone()),
            ("branch", lambda: one(facts).get_branch("x")),
            ("frame", lambda: Simulation(dataset=one(facts).to_input_dataframe())),
            ("month", None),
        ):
            try:
                got.append(
                    what + "="
                    + (
                        status(make())
                        if make
                        else status(one(facts), "2026-07")
                    )
                )
            except Exception as e:
                got.append(f"{what}={type(e).__name__}:{str(e)[:80]}")
        s = one(facts)
        try:
            from policyengine_core.reforms import Reform

            s.apply_reform(Reform.from_dict(raise_limit, country_id="uk"))
            got.append("apply=" + status(s))
        except Exception as e:
            got.append(f"apply={type(e).__name__}:{str(e)[:80]}")
        lines.append(f"[{label}] " + " ".join(got))
    lines.append("years " + " ".join(f"{y}{status(one(FACTS), y)}" for y in range(2024, 2029)))
    show(["CON " + " ## ".join(lines[i : i + 2]) for i in range(0, len(lines), 2)])


# ---- the law, worked out again ---------------------------------------------


def last_friday_of_june(year):
    d = date(year, 6, 30)
    while d.weekday() != 4:
        d -= timedelta(1)
    return d


def birthday(born, years):
    try:
        return born.replace(year=born.year + years)
    except ValueError:
        return date(born.year + years, 3, 1)


def first_day(born):
    five = birthday(born, 5)
    days = [date(y, m, d) for y in (five.year, five.year + 1) for m, d in ((3, 31), (8, 31), (12, 31))]
    return min(d for d in days if d >= five)


def last_day(born, term):
    """Section 8(3); term is the (month, day) the school year begins."""
    sixteen = birthday(born, 16)
    friday = last_friday_of_june(sixteen.year)
    if sixteen <= friday:
        return friday
    if sixteen < date(sixteen.year, *term):
        return friday
    return last_friday_of_june(sixteen.year + 1)


def of_age(born, on, term):
    return first_day(born) <= on <= last_day(born, term)


LIMITS = dict(low=2, high=3, eight=8, eleven=11, over=2, six=6, fifteen=15, count=3)


def eligible(f, L=LIMITS):
    """Schedule 35B paragraphs 2, 4, 6, 9, 11 and 12 for one child of school age."""
    if not f["csa"] or not f["school"]:
        return False
    limit = L["low"] if f["age"] < L["eight"] else L["high"]
    near = not f["nearer"]
    if near and f["walk"] <= limit and (f["mobility"] or f["unsafe"]):
        return True
    if near and f["walk"] > limit and not f["boarding"]:
        return True
    if not f["low_income"] or not f["walk"] > L["over"]:
        return False
    if L["eight"] <= f["age"] < L["eleven"] and near:
        return True
    if f["age"] >= L["eleven"]:
        if f["road"] <= L["six"] and f["count"] < L["count"]:
            return True
        if f["road"] <= L["fifteen"] and f["belief"] and not f["belief_nearer"]:
            return True
    return False


POSSIBLE = {
    "csa": [True, False], "school": [True, False], "nearer": [True, False], "boarding": [True, False],
    "walk": [0, 2, 2.01, 2.45, 2.6, 3, 3.01, 4], "road": [0, 6, 6.01, 15, 15.01], "count": [0, 2, 3, 9],
    "mobility": [True, False], "unsafe": [True, False], "low_income": [True, False],
    "belief": [True, False], "belief_nearer": [True, False],
}
NAMES = {
    "csa": "compulsory_school_age", "school": "qualifying_school", "nearer": "nearer_school_arrangements",
    "boarding": "suitable_boarding_arrangements", "walk": "walking_distance", "road": "road_distance",
    "count": "nearer_suitable_school_count", "mobility": "mobility_assessment", "unsafe": "route_safety",
    "low_income": "financial_basis", "belief": "religion_or_belief_preference",
    "belief_nearer": "nearer_suitable_belief_school",
}


def draw(r, L):
    on = date(2026, 1, 1) + timedelta(r.randrange(365))
    if r.random() < 0.25:
        on = r.choice([date(2026, 8, 31), date(2026, 9, 1), date(2026, 6, 26), date(2026, 6, 27), date(2026, 3, 31), date(2026, 12, 31), date(2026, 1, 1)])
    if r.random() < 0.5:
        y = r.choice([5, 8, 11, 16])
        try:
            born = on.replace(year=on.year - y)
        except ValueError:
            born = on - timedelta(365 * y)
        born += timedelta(r.choice([-1, 0, 1]))
    elif r.random() < 0.4:
        born = r.choice([date(2026 - r.choice([5, 8, 11, 15, 16, 17]), *md) for md in ((8, 31), (9, 1), (9, 2), (3, 31), (4, 1), (12, 31), (1, 1), (2, 28))])
    else:
        born = on - timedelta(r.randrange(4 * 365, 17 * 365))
    term = r.choice([(8, 20), (9, 1), (9, 3), (9, 8)])
    f = {k: r.choice(v) for k, v in POSSIBLE.items()}
    f["age"] = on.year - born.year - ((on.month, on.day) < (born.month, born.day))
    f["csa"] = of_age(born, on, term)
    f["school"] = r.random() < 0.9
    f["nearer"] = r.random() < 0.4
    f["mobility"], f["unsafe"] = r.random() < 0.2, r.random() < 0.2
    f["low_income"] = r.random() < 0.7
    f["walk"] = r.choice([0, 1.9999999, 2, 2.0000001, 2.4, 2.5, 3, 3.0000001, 3.4, 4, 9])
    f["road"] = r.choice([0.5, 5.9, 6, 6.0000001, 10, 15, 15.0000001, 30])
    f["count"] = r.choice([0, 1, 2, 3, 4])
    return on, born, f


def enter(on, born, f, r):
    yes = {True: "YES", False: "NO"}
    g = {NAMES[k]: yes[f[k]] for k in ("csa", "school", "nearer", "boarding", "belief", "belief_nearer")}
    g |= {NAMES[k]: f[k] for k in ("walk", "road", "count")}
    g["mobility_assessment"] = (
        r.choice(["UNABLE_EVEN_ACCOMPANIED_DUE_TO_SEN_DISABILITY_OR_MOBILITY", "ABLE_ONLY_IF_ACCOMPANIED_AND_PARENT_CANNOT_REASONABLY_ACCOMPANY"])
        if f["mobility"] else "ABLE_TO_WALK"
    )
    g["route_safety"] = (
        r.choice(["UNSAFE_EVEN_ACCOMPANIED_NO_REASONABLE_SAFE_ALTERNATIVE", "SAFE_ONLY_IF_ACCOMPANIED_AND_PARENT_CANNOT_REASONABLY_ACCOMPANY"])
        if f["unsafe"] else "SAFE_ACCOMPANIED_ROUTE"
    )
    g["financial_basis"] = "TARGETED_FSM_512ZB4" if f["low_income"] else "NEITHER_TARGETED_FSM_NOR_CURRENT_MAX_WTC"
    return FACTS | g | {"assessment_date": str(on), "verified_date_of_birth": str(born)}


def over(f, gone, L):
    found = set()
    for values in itertools.product(*(POSSIBLE[k] for k in gone)):
        found.add(eligible(f | dict(zip(gone, values)), L))
    return found


@need
@pytest.mark.parametrize("seed", range(4))
def test_law(seed):
    r = random.Random(1000 + seed)
    L, kwargs = LIMITS, {}
    if seed == 3:
        L = LIMITS | {"low": 2.4, "six": 5.9, "count": 2, "over": 2.5}
        base = "gov.dfe.school_travel."
        kwargs["reform"] = {
            base + k: {"2026-01-01.2026-12-31": v}
            for k, v in {
                "walking_distance_under_age_boundary": 2.4,
                "secondary_maximum_road_distance": 5.9,
                "secondary_nearer_school_count_limit": 2,
                "extended_rights_minimum_walking_distance": 2.5,
            }.items()
        }
    children, expected, kinds, raw = [], [], [], []
    for i in range(3000):
        on, born, f = draw(r, L)
        g = enter(on, born, f, r)
        kind = r.choice(["whole", "whole", "gone", "gone", "invalid", "wtc", "csa", "nation", "context"])
        want = "Y" if eligible(f, L) else "N"
        if kind == "gone":
            gone = r.sample(sorted(POSSIBLE), r.choice([1, 1, 2, 3, 4]))
            for k in gone:
                g[NAMES[k]] = -1 if k in ("walk", "road", "count") else "UNKNOWN"
            known = f
            pool = list(gone)
            if "csa" in gone and False:
                pass
            found = over(known, pool, L)
            want = "M" if len(found) == 2 else ("Y" if found == {True} else "N")
        elif kind == "invalid":
            k = r.choice(sorted(set(POSSIBLE)))
            g[NAMES[k]] = r.choice([-2, -0.5, float("inf")]) if k in ("walk", "road", "count") else 99
            if k == "count" and r.random() < 0.5:
                g[NAMES[k]] = 1.5
            found = over(f, [k], L)
            want = "I" if len(found) == 2 else ("Y" if found == {True} else "N")
        elif kind == "wtc":
            g["financial_basis"] = "MAX_WTC_ONLY"
            found = over(f, ["low_income"], L)
            want = "C" if len(found) == 2 else ("Y" if found == {True} else "N")
        elif kind == "csa":
            said = not f["csa"]
            g["compulsory_school_age"] = "YES" if said else "NO"
            ages = {of_age(born, on, t) for t in ((8, 1), (9, 30))}
            if said in ages:
                want = "Y" if eligible(f | {"csa": said}, L) else "N"
            else:
                # The dates rule the certificate out: no firm answer unless another fact settles it.
                found = {eligible(f | {"csa": v}, L) for v in (True, False)}
                want = "I" if len(found) == 2 else "N"
        elif kind == "nation":
            g["assessment_territory"] = "OTHER_TERRITORY"
            want = "C"
        elif kind == "context":
            g["assessment_context"] = r.choice(["ALTERNATIVE_PROVISION", "DUAL_REGISTRATION", "CONTINUED_PROTECTED"])
            want = "C"
        children.append(g)
        expected.append(want)
        kinds.append(kind)
        raw.append((str(on), str(born), f))
    ids = [f"c{i}" for i in range(len(children))]
    sim = Simulation(
        situation={
            "people": {n: {P + k: {2026: v} for k, v in g.items()} for n, g in zip(ids, children)},
            "benunits": {"b": {"members": ids}},
            "households": {"h": {"members": ids}},
        },
        **kwargs,
    )
    got = status(sim)
    wrong = [i for i in range(len(ids)) if got[i] != expected[i]]
    tally = {}
    for g_, k in zip(got, kinds):
        tally[k + g_] = tally.get(k + g_, 0) + 1
    lines = [f"LAW seed={seed} n={len(ids)} wrong={len(wrong)} {tally}"]
    lines += [f"LAW bad {kinds[i]} want {expected[i]} got {got[i]} {raw[i]} {children[i]['compulsory_school_age']}"[:480] for i in wrong[:4]]
    show(lines)
