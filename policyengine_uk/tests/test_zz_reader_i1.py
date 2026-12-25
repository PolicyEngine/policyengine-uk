"""Throwaway: compares one commit with another on made-up homes. Not for merging."""
import hashlib, math, random
from fractions import Fraction
import numpy as np, pandas as pd, pytest
from policyengine_uk import Simulation, Microsimulation
from policyengine_uk.data import UKSingleYearDataset

HPI = "gov.economic_assumptions.indices.obr.house_prices"
CPI = "gov.economic_assumptions.indices.obr.lagged_cpi"
BANDS = [(2_000_000, 2500), (2_500_000, 3500), (3_500_000, 5000), (5_000_000, 7500)]
S = "high_value_council_tax_surcharge"
DEF = "gov.hmrc.council_tax.high_value_surcharge.deferral"
REGIONS = ["LONDON", "SOUTH_EAST", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
ENG = {"LONDON", "SOUTH_EAST", "NORTH_EAST"}
TEN = ["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"]
BASE = Simulation(situation={"people": {"a": {}}}).tax_benefit_system
HAS = S + "_deferred" in BASE.variables
ADD = "additional_home_value" in BASE.variables


def lv(path, y, sys=BASE):
    return Fraction(str(sys.parameters.get_child(path)(f"{y}-01-01")))


def charge(value, entered, year, sys=BASE):
    """The law's charge: band of the value in 2026 prices, amount from the published table and CPI."""
    if year < 2028 or value <= 0:
        return 0.0
    v26 = Fraction(str(value)) * lv(HPI, 2026, sys) / lv(HPI, entered, sys)
    a = 0
    for t, c in BANDS:
        if v26 >= t:
            a = c
    return float(a * lv(CPI, year) / lv(CPI, 2028))


def pennies(entered, sys=BASE):
    out = []
    for t, _ in BANDS:
        p = math.ceil(Fraction(t) * lv(HPI, entered, sys) / lv(HPI, 2026, sys) * 100)
        out += [(p - 1) / 100, p / 100, (p + 1) / 100]
    return out


def h(*arrays):
    return hashlib.sha256(b"".join(np.round(np.asarray(a, dtype=float), 2).tobytes() for a in arrays)).hexdigest()[:10]


def draw(year, n, seed):
    r = random.Random(seed * 10000 + year)
    lim = pennies(year)
    ppl, bu, hh, info = {}, {}, {}, []
    for i in range(n):
        kind = r.choice(["one", "couple", "couple_kids", "two_families", "pensioners"])
        ages = {"one": [r.randint(20, 90)], "couple": [r.randint(25, 60)] * 2, "couple_kids": [35, 37, r.randint(0, 15), 5],
                "two_families": [55, 57, 28, 3], "pensioners": [70, r.randint(68, 95)]}[kind]
        names = []
        for j, a in enumerate(ages):
            p = {"age": {year: a}}
            if a >= 18:
                p["employment_income"] = {year: r.choice([0, 0, 12570, 20000, 50270, r.randint(1, 90000), 150000])}
                p["private_pension_income"] = {year: r.choice([0, 0, r.randint(1, 30000)])}
                p["savings_interest_income"] = {year: r.choice([0, 500, r.randint(0, 3000)])}
                if r.random() < 0.1:
                    p["self_employment_income"] = {year: r.choice([-5000, 8000])}
            ppl[f"p{i}_{j}"] = p
            names.append(f"p{i}_{j}")
        if kind == "two_families":
            bu[f"b{i}a"] = {"members": names[:2]}
            bu[f"b{i}b"] = {"members": names[2:]}
        else:
            bu[f"b{i}"] = {"members": names}
        v = r.choice([0, -1, 250000, r.choice(lim), r.choice(lim), r.choice(lim), r.randint(1_500_000, 9_000_000), 1e8])
        reg, ten = r.choice(REGIONS + ["LONDON"] * 4), r.choice(TEN + ["OWNED_OUTRIGHT"] * 3)
        sav = r.choice([0, -10, 16000, 16001, 100000])
        hh[f"h{i}"] = {"members": names, "region": {year: reg}, "tenure_type": {year: ten}, "main_residence_value": {year: v},
                       "savings": {year: sav}, "council_tax": {year: r.choice([0, 1500, 3000])}}
        info.append((kind, reg, ten, v))
    return {"people": ppl, "benunits": bu, "households": hh}, info


@pytest.mark.parametrize("year", [2015, 2017, 2019, 2021, 2023, 2025, 2026, 2027, 2028, 2029, 2030, 2031, 2032, 2033, 2035])
def test_a_drawn_homes(year):
    sit, info = draw(year, 250, 7)
    sim = Simulation(situation=sit)
    c = sim.calculate(S, year)
    rest = [sim.calculate(v, year) for v in ("household_tax", "gov_tax", "household_net_income", "household_benefits")]
    want = np.array([charge(v, year, year) if reg in ENG and ten.startswith("OWNED") else 0.0 for _, reg, ten, v in info])
    bad = np.flatnonzero(np.abs(c - want) > 0.02)
    pytest.fail(f"AA {year} homes 250 charged {int((c>0).sum())} sum {float(np.sum(c)):.2f} hash charge {h(c)} tax/gov/net/ben {' '.join(h(x) for x in rest)} "
                f"off-law {len(bad)} {[(info[i], float(c[i]), round(want[i],2)) for i in bad[:2]]}")


@pytest.mark.parametrize("entered", [2023, 2026, 2028])
def test_b_projected(entered):
    out = []
    vals = pennies(entered) + [1_999_999.0, 2_345_678.9, 9e6, 0.0]
    n = len(vals)
    sit = {"people": {f"p{i}": {"age": {entered: 40}} for i in range(n)},
           "households": {f"h{i}": {"members": [f"p{i}"], "region": {entered: "LONDON"}, "tenure_type": {entered: "OWNED_OUTRIGHT"},
                                    "main_residence_value": {entered: v}} for i, v in enumerate(vals)}}
    ids = np.array(random.Random(3).sample(range(1, 500), n))
    ds = UKSingleYearDataset(person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 40, "employment_income": 0.0}),
                             benunit=pd.DataFrame({"benunit_id": ids}),
                             household=pd.DataFrame({"household_id": ids, "household_weight": 1.0, "rent": 0.0, "council_tax": 0.0, "region": "LONDON",
                                                     "tenure_type": "OWNED_OUTRIGHT", "main_residence_value": vals}), fiscal_year=entered)
    for name, sim, order in (("situation", Simulation(situation=sit), np.arange(n)), ("dataset", Microsimulation(dataset=ds), np.argsort(ids))):
        for y in range(2028, 2036):
            got = np.asarray(sim.calculate(S, y), dtype=float)
            want = np.array([charge(vals[i], entered, y) for i in order])
            bad = np.flatnonzero(np.abs(got - want) > 0.02)
            out.append(f"{name[0]}{y}:{len(bad)}" + "".join(f"[{vals[order[i]]:.2f} got {got[i]:.0f} want {want[i]:.0f}]" for i in bad[:2]))
    pytest.fail(f"BB entered {entered}, homes off the law in each year: " + " ".join(out))


def one(year=2028, adults=1, person=None, home=None, second=None, reform=None):
    people = {"a": {"age": {year: 60}, **{k: {year: v} for k, v in (person or {}).items()}}}
    if second is not None:
        people["b"] = {"age": {year: 60}, **{k: {year: v} for k, v in second.items()}}
    H = {"region": "LONDON", "tenure_type": "OWNED_OUTRIGHT", "main_residence_value": 2_300_000, "council_tax": 0, **(home or {})}
    return Simulation(situation={"people": people, "benunits": {"u": {"members": list(people)}},
                                 "households": {"h": {"members": list(people), **{k: {year: v} for k, v in H.items()}}}}, reform=reform)


def test_c_deferral_against_hand_rules():
    if not HAS:
        pytest.fail("CC no deferral here")
    r, year = random.Random(99), 2028
    for attempt in [0]:
        ppl, bu, hh, exp, desc = {}, {}, {}, [], []
        for i in range(400):
            fam = r.choice([1, 2, 3])
            inc, names, dis = 0, [], False
            for j in range(fam):
                e, pp, si = r.choice([0, 9000, 15000, 17500, 35000, 35001, 60000]), r.choice([0, 0, 5000, 17500]), r.choice([0, 0, 100])
                p = {"age": {year: 45 if j < 2 else 25}, "employment_income": {year: e}, "private_pension_income": {year: pp}, "savings_interest_income": {year: si}}
                if r.random() < 0.05:
                    p["council_tax_liability_disregard_category"] = {year: "SEVERELY_MENTALLY_IMPAIRED"}
                    dis = True
                inc += e + pp + si
                ppl[f"p{i}_{j}"] = p
                names.append(f"p{i}_{j}")
            bu[f"b{i}"] = {"members": names[:2]}
            if fam == 3:
                bu[f"c{i}"] = {"members": names[2:]}
            sav, sh, isa, cash = r.choice([0, 6000, 16000, 16001, 40000]), r.choice([0, 0, 1000, 10000]), r.choice([0, 0, 5000]), r.choice([0, 0, 2000])
            let, debt = r.choice([(0, 0), (0, 0), (0, 0), (200000, 180000), (200000, 170000), (200000, 500000)])
            land = r.choice([0, 0, 0, 10000])
            cap = sav + 0.9 * sh + isa + cash + max(0, 0.9 * let - debt) + 0.9 * land
            reg, ten, v = r.choice(["LONDON"] * 5 + ["WALES"]), r.choice(["OWNED_OUTRIGHT"] * 4 + ["RENT_PRIVATELY"]), r.choice([1_900_000, 2_300_000, 3_000_000, 6_000_000])
            hh[f"h{i}"] = {"members": names, **{k: {year: x} for k, x in dict(region=reg, tenure_type=ten, main_residence_value=v, savings=sav, directly_held_shares=sh,
                stocks_and_shares_isa=isa, cash_isa=cash, other_residential_property_value=let, other_residential_property_secured_debt=debt, owned_land=land,
                private_pension_wealth=r.choice([0, 300000])).items()}}
            owed = charge(v, year, year) if reg == "LONDON" and ten.startswith("OWN") else 0
            exp.append((owed, owed if (inc <= 35000 or cap <= 16000 or dis) else 0))
            desc.append((inc, cap, dis, sav, sh, isa, cash, let, debt, land))
        sit = {"people": ppl, "benunits": bu, "households": hh}
        off, on = Simulation(situation=sit), Simulation(situation=sit, reform={f"{DEF}.deduct_from_tax": {str(year): True}})
        exp = np.array(exp, dtype=float)
        d, owed = on.calculate(S + "_deferred", year), on.calculate(S + "_liability", year)
        bad = np.flatnonzero((np.abs(d - exp[:, 1]) > 0.01) | (np.abs(owed - exp[:, 0]) > 0.01))
        lines = [f"CC homes 400 owing {int((owed>0).sum())} deferring {int((d>0).sum())} off hand rules {len(bad)} {[(desc[i], float(d[i]), exp[i].tolist()) for i in bad[:3]]}"]
        for v, sign in ((S, -1), ("household_tax", -1), ("gov_tax", -1), ("household_net_income", 1), ("household_benefits", 0)):
            diff = on.calculate(v, year) - off.calculate(v, year)
            lines.append(f"CC switch {v}: homes where change is not {sign} x deferred: {int((np.abs(diff - sign * d) > 0.05).sum())}")
        pytest.fail("\n".join(lines))


def test_d_disability():
    if not HAS:
        pytest.fail("DD no deferral here")
    rich = {"employment_income": 96000}
    band, cat, D = "has_council_tax_disabled_band_reduction", "council_tax_liability_disregard_category", S + "_deferred"
    pip = {**rich, "pip_dl": 8500}
    cases = {
        "nothing": (rich, {}), "enhanced PIP, no decision": (pip, {}), "PIP standard 3,800": ({**rich, "pip_dl": 3800}, {}),
        "PIP, band no": (pip, {band: False}), "PIP, category not disregarded": ({**pip, cat: "NOT_DISREGARDED"}, {}),
        "PIP, both no": ({**pip, cat: "NOT_DISREGARDED"}, {band: False}), "impaired, band no": ({**rich, cat: "SEVERELY_MENTALLY_IMPAIRED"}, {band: False}),
        "band yes": (rich, {band: True}), "PIP, student category": ({**pip, cat: "STUDENTS_ETC"}, {}),
    }
    out = []
    for k, (p, hm) in cases.items():
        out.append(f"DD {k}: deferred {float(one(person=p, home={'savings': 60000, **hm}).calculate(D, 2028)[0]):.0f}")
    y = 2028
    for other in (None, True, False):
        homes = {"mine": {"members": ["a"]}, "other": {"members": ["b"]}}
        for x in homes.values():
            x.update({k: {y: v} for k, v in dict(region="LONDON", tenure_type="OWNED_OUTRIGHT", main_residence_value=2_300_000, savings=60000).items()})
        if other is not None:
            homes["other"][band] = {y: other}
        sim = Simulation(situation={"people": {"a": {"age": {y: 60}, "employment_income": {y: 96000}, "pip_dl": {y: 8500}}, "b": {"age": {y: 60}, "employment_income": {y: 96000}}},
                                    "benunits": {"u": {"members": ["a"]}, "w": {"members": ["b"]}}, "households": homes})
        out.append(f"DD two homes in one run, PIP in mine, other home's band entered {other}: deferred mine/other {sim.calculate(D, y).tolist()}")
    pytest.fail("\n".join(out))


def test_e_reforms():
    out = []
    refs = {"none": None, "index +10% in 2028": {HPI: {"2028-01-01.2028-12-31": float(lv(HPI, 2028)) * 1.1}}, "threshold 1.5m": {"gov.hmrc.council_tax.high_value_surcharge.amount[1].threshold": {"2028": 1_500_000}},
            "abolish council tax": {"gov.contrib.abolish_council_tax": {"2028": True}}}
    for k, ref in refs.items():
        for v in (1_700_000, 2_110_000, 2_200_000, 2_300_000):
            sim = one(home={"main_residence_value": v}, reform=ref)
            out.append(f"EE {k} home {v}: charge {float(sim.calculate(S, 2028)[0]):.2f} tax {float(sim.calculate('household_tax', 2028)[0]):.2f} net {float(sim.calculate('household_net_income', 2028)[0]):.2f}")
    pytest.fail(" | ".join(out[:8]) + "\n" + " | ".join(out[8:]))


def test_f_additional():
    if not ADD:
        pytest.fail("FF no additional home here")
    out, A = [], {"additional_home_value": 3_200_000, "additional_home_country": "ENGLAND"}
    for ten in ("OWNED_OUTRIGHT", "RENT_FROM_COUNCIL", "SHARED_OWNERSHIP"):
        for reg in ("LONDON", "SCOTLAND"):
            try:
                sim = one(home={**A, "tenure_type": ten, "region": reg})
                out.append(f"{ten}/{reg}: {float(sim.calculate(S, 2028)[0]):.0f}")
            except Exception as e:
                out.append(f"{ten}/{reg}: {type(e).__name__}")
    zero = [y for y in range(2015, 2028) if float(one(year=y, home={**A, "main_residence_value": 9e6}).calculate(S, y)[0]) != 0]
    sim = one(year=2026, home=A)
    carried = [round(float(sim.calculate(S, y)[0]), 2) for y in range(2026, 2036)]
    rich = {"employment_income": 150000}
    trap = one(person=rich, home={**A, "savings": 10000}).calculate(S + "_deferred", 2028)[0]
    told = one(person=rich, home={**A, "savings": 10000, "other_residential_property_value": 3_200_000}).calculate(S + "_deferred", 2028)[0]
    a0, a1 = one(home={"savings": 0}), one(home={**A, "savings": 0})
    moved = {v: round(float(a1.calculate(v, 2028)[0] - a0.calculate(v, 2028)[0]), 2) for v in (S, "household_tax", "gov_tax", "household_net_income", "household_benefits", "universal_credit", "council_tax_benefit", "total_wealth")if v in BASE.variables}
    pytest.fail("FF " + " ".join(out) + f"\nFF years before 2028 with a charge: {zero}; entered 2026, 2026-2035: {carried}\nFF second home only in additional_home_value, income 150k, savings 10k: deferred {float(trap):.0f}; also in other property: {float(told):.0f}\nFF adding the home moves {moved}")
