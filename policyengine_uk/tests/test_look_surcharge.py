import math, random
from fractions import Fraction
import numpy as np, pandas as pd, pytest
from policyengine_uk import Simulation, Microsimulation
from policyengine_uk.data import UKSingleYearDataset, UKMultiYearDataset
from policyengine_uk.tests.test_high_value_council_tax_surcharge_additional_home import (
    from_dataset, from_situation, house_price_reform, HOUSE_PRICES, THRESHOLDS, BELOW_AND_AT)

L = []


def print(*a):
    L.append(a)


S = "high_value_council_tax_surcharge"


@pytest.mark.parametrize("build", [from_situation, from_dataset])
def test_report(build):
    v = [2_139_475.38, 2_139_475.39, 2_139_475.40]
    home = {"region": ["LONDON"] * 3 + ["WALES"] * 3, "tenure_type": ["OWNED_OUTRIGHT"] * 3 + ["RENT_PRIVATELY"] * 3,
            "main_residence_value": v + [0.0] * 3, "additional_home_value": [0.0] * 3 + v,
            "additional_home_country": ["UNKNOWN"] * 3 + ["ENGLAND"] * 3}
    sim = build(home, {HOUSE_PRICES: {"2028": 1.23774}}, 2028)
    out = np.asarray(sim.calculate(S, 2028)).tolist()
    assert out == [0, 0, 2500] * 2, out
    print("REPORT", out)


def test_drawn():
    rng = random.Random(77)
    wrong = []
    for draw in range(14):
        path = {}
        level = round(rng.uniform(0.6, 2.5), 5)
        for y in range(2024, 2036):
            path[y] = level
            level = round(level * rng.uniform(0.97, 1.09), rng.choice([2, 5]))
        ds = draw % 2
        entered = rng.choice([2024, 2025, 2026, 2027, 2028, 2030, 2032] if ds else list(range(2024, 2036)))
        values = []
        for t in THRESHOLDS:
            p = math.ceil(Fraction(t) * Fraction(str(path[entered])) / Fraction(str(path[2026])) * 100)
            values += [(p - 1) / 100, p / 100]
        n = len(values)
        home = {"region": ["LONDON"] * n + ["WALES"] * n, "tenure_type": ["OWNED_WITH_MORTGAGE"] * n + ["RENT_PRIVATELY"] * n,
                "main_residence_value": values + [0.0] * n, "additional_home_value": [0.0] * n + values,
                "additional_home_country": ["UNKNOWN"] * n + ["ENGLAND"] * n}
        sim = (from_dataset if ds else from_situation)(home, house_price_reform(path), entered)
        years = [y for y in range(2028, 2036) if y >= entered]
        rng.shuffle(years)
        cpi = sim.tax_benefit_system.parameters.get_child("gov.economic_assumptions.indices.obr.lagged_cpi")
        for y in years:
            want = np.tile(np.array(BELOW_AND_AT, float).ravel(), 2) * cpi(f"{y}-01-01") / cpi("2028-01-01")
            got = np.asarray(sim.calculate(S, y))
            if not np.allclose(got, want, atol=0.01, rtol=0):
                wrong.append((draw, ds, entered, y, got.tolist()))
    assert not wrong, wrong


def one(people):
    return {"people": {f"a{i}": {"age": {2026: 40}} for i in range(len(people))},
            "households": {f"h{i}": {"members": [f"a{i}"], **p} for i, p in enumerate(people)}}


def test_edges():
    E = {"2026": "ENGLAND"}
    main = lambda region, v, t="OWNED_OUTRIGHT": {"region": {"2026": region}, "tenure_type": {"2026": t}, "main_residence_value": v}
    add = lambda c, v: {"region": {"2026": "SCOTLAND"}, "tenure_type": {"2026": "RENT_PRIVATELY"}, "additional_home_value": v, **({"additional_home_country": {"2026": c}} if c else {})}
    sit = one([
        main("LONDON", {"2026": 2_000_000}), main("LONDON", {"2026": 1_999_999.99}), main("WALES", {"2026": 9e6}),
        main("LONDON", {"2026": 9e6}, "RENT_PRIVATELY"), main("LONDON", {"2026": 0}), main("LONDON", {"2026": -5e6}),
        add("ENGLAND", {"2026": 5_000_000}), add("ENGLAND", {"2026": 4_999_999.99}), add("SCOTLAND", {"2026": 9e6}),
        add("NORTHERN_IRELAND", {"2026": 9e6}), add(None, {"2026": 9e6}), add("ENGLAND", {"2026": -5e6}), {"region": {"2026": "LONDON"}},
    ])
    sim = Simulation(situation=sit)
    want = [2500, 0, 0, 0, 0, 0, 7500, 5000, 0, 0, 0, 0, 0]
    assert sim.calculate(S, 2028).tolist() == want
    assert sim.calculate(S, 2027).tolist() == [0] * 13
    assert sim.clone().calculate(S, 2028).tolist() == want
    tr = Simulation(situation=sit); tr.trace = True
    assert tr.calculate(S, 2028).tolist() == want
    b = sim.get_branch("other")
    b.set_input("main_residence_value", 2028, np.full(13, 9e6))
    assert b.calculate(S, 2028).tolist() == [7500, 7500, 0, 0, 7500, 7500, 7500, 5000, 0, 0, 0, 0, 0][:12] + [0]
    print("BRANCH", b.calculate(S, 2028).tolist())
    assert sim.calculate(S, 2028).tolist() == want
    # threshold reform, to the penny
    r = Simulation(situation=one([main("LONDON", {"2026": 1_500_000}), main("LONDON", {"2026": 1_499_999.99})]),
        reform={"gov.hmrc.council_tax.high_value_surcharge.amount[1].threshold": {"2028-01-01.2040-12-31": 1_500_000}})
    print("THRESH", r.calculate(S, 2028).tolist(), r.calculate(S, 2033).tolist())
    assert r.calculate(S, 2028).tolist() == [2500, 0]
    assert False, L


def test_later_only_and_gap_years():
    """An amount for a later year only; amounts for two years."""
    m = {"region": {"2026": "LONDON"}, "tenure_type": {"2026": "OWNED_OUTRIGHT"}}
    sim = Simulation(situation=one([{**m, "main_residence_value": {"2030": 9e6}}, {**m, "main_residence_value": {"2026": 9e6, "2030": 1e6}}]))
    assert sim.calculate(S, 2028).tolist() == [0, 7500]
    assert sim.calculate(S, 2030)[1] == 0 and sim.calculate(S, 2031)[0] > 7500


def test_multi_year_dataset():
    def ds(year, v):
        i = np.array([1, 2])
        return UKSingleYearDataset(person=pd.DataFrame({"person_id": i, "person_benunit_id": i, "person_household_id": i, "age": 40, "employment_income": 0.0}),
            benunit=pd.DataFrame({"benunit_id": i}),
            household=pd.DataFrame({"household_id": i, "household_weight": 1.0, "rent": 0.0, "council_tax": 0.0, "region": "LONDON", "tenure_type": "OWNED_OUTRIGHT", "main_residence_value": v}), fiscal_year=year)
    path = {2024: .9, 2026: 1.0, 2027: 1.06, 2028: 1.1, 2029: 1.13, 2030: 1.2, 2031: 1.26, 2032: 1.4, 2033: 1.43}
    sim = Microsimulation(dataset=UKMultiYearDataset(datasets=[ds(2026, [2e6, 1_999_999.99]), ds(2028, [2.2e6, 2_199_999.99])]), reform=house_price_reform(path))
    out = {y: np.asarray(sim.calculate(S, y)).tolist() for y in (2028, 2029, 2030, 2033)}
    print("MULTI", out)
    assert all(v[0] > 2400 and v[1] == 0 for v in out.values()), out
    base = sim.baseline.calculate(S, 2028)
    print("BASE", np.asarray(base).tolist())
    assert False, L


def test_old_and_new_on_own_index():
    """BODY: under this branch's index no whole-pence main home moves."""
    p = Simulation(situation={"people": {"a": {}}}).tax_benefit_system.parameters
    i = p.get_child(HOUSE_PRICES)
    print("INDEX", {y: i(f"{y}-01-01") for y in range(2021, 2037)})
    assert False, L
