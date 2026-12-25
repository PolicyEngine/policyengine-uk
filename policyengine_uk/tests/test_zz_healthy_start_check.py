"""Throwaway check of Healthy Start; not for merging."""

import itertools
import random
from collections import OrderedDict
from datetime import date, timedelta

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
PREFIX = "gov.dhsc.healthy_start."


def pos(d):
    """Months on the grid of 6ths, by days."""
    y, m = (d.year, d.month) if d.day >= 6 else (
        (d.year, d.month - 1) if d.month > 1 else (d.year - 1, 12)
    )
    first = date(y, m, 6)
    after = date(y + (m == 12), m % 12 + 1, 6)
    return 12 * y + m - 1 + (d - first).days / (after - first).days


def ymd(d):
    return d.year * 10000 + d.month * 100 + d.day


def legal_age(born, year):
    return year - born.year - ((10, 6) < (born.month, born.day))


def rand_date(rnd, a, b):
    d = a + timedelta(days=rnd.randint(0, (b - a).days))
    return d.replace(day=min(d.day, 28))


def build(families, year):
    """families: list of dict(people={name: inputs}, unit=inputs, region=)."""
    s = {"people": {}, "benunits": {}, "households": {}}
    base = dict(is_parent=False, employment_income=0, income_support_reported=0,
                jsa_income_reported=0, is_looked_after_by_local_authority=False,
                healthy_start_mother_location="UNKNOWN",
                healthy_start_estimated_delivery_date=0,
                healthy_start_pregnancy_paid_weeks=0,
                uc_is_ineligible_partner=False,
                current_education="NOT_IN_EDUCATION",
                is_claimant_or_partner=False)
    unit = dict(universal_credit=0, uc_earned_income_before_work_allowance=0,
                income_support=0, working_tax_credit=0, child_tax_credit=0,
                tax_credits_current_year_income=0, claimant_or_partner_jsa_income=0,
                claimant_or_partner_esa_income=0, pension_credit=0,
                child_minimum_guarantee_addition=0, would_claim_healthy_start=True)
    for i, f in enumerate(families):
        names = []
        for n, kw in f["people"].items():
            d = dict(base)
            d.update(kw)
            born = d.pop("born")
            d["age"] = legal_age(born, year)
            d["date_of_birth"] = ymd(born)
            s["people"][f"{n}_{i}"] = {k: {year: v} for k, v in d.items()}
            names.append(f"{n}_{i}")
        s["benunits"][f"u{i}"] = {"members": names, **{k: {year: v} for k, v in {**unit, **f["unit"]}.items()}}
        s["households"][f"h{i}"] = {"members": names, "region": {year: f.get("region", "LONDON")}}
    return s


def run(families, year, reform=None):
    s = build(families, year)
    got = np.asarray(Simulation(situation=s, reform=reform).calculate("healthy_start_vouchers", year), float)
    return dict(zip(s["people"], got))


UNITS = {
    "UC": dict(universal_credit=1000),
    "UC_AT": dict(universal_credit=1000, uc_earned_income_before_work_allowance=4896),
    "UC_OVER": dict(universal_credit=1000, uc_earned_income_before_work_allowance=4897),
    "IS": dict(income_support=1000),
    "JSA": dict(claimant_or_partner_jsa_income=1000),
    "CTC_AT": dict(child_tax_credit=1000, tax_credits_current_year_income=16190),
    "CTC_OVER": dict(child_tax_credit=1000, tax_credits_current_year_income=16191),
    "CTC_WTC": dict(child_tax_credit=1000, working_tax_credit=100),
    "PC": dict(pension_credit=1000, child_minimum_guarantee_addition=1000),
    "PC_NOCHILD": dict(pension_credit=1000),
    "ESA": dict(claimant_or_partner_esa_income=1000),
    "NONE": {},
}
CHILD_ROUTE = {"UC", "UC_AT", "IS", "JSA", "CTC_AT", "PC"}
OLDER = {"IS", "JSA", "CTC_AT"}


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("year,rate", [(2020, 0), (2021, 4.25), (2024, 4.25), (2026, 4.65), (2028, 4.65)])
def test_documented_rule_in_drawn_families(year, rate, seed):
    rnd = random.Random(1000 * year + seed)
    reform, p = None, dict(child=4, first=1, mult=2, mum=16)
    if seed >= 3 and rate:
        p = dict(child=rnd.choice([0, 1, 2, 5]), first=rnd.choice([1, 2]), mult=rnd.choice([1, 1.5, 3, 0.5]), mum=rnd.choice([16, 18, 21]))
        reform = {PREFIX + "child_age_limit": {str(year): p["child"]}, PREFIX + "higher_rate_age_limit": {str(year): p["first"]},
                  PREFIX + "higher_rate_multiplier": {str(year): p["mult"]}, PREFIX + "mother_age_limit": {str(year): p["mum"]}}
    start, end = pos(date(year, 4, 6)), pos(date(year, 4, 6)) + 12
    families, facts = [], []
    for i in range(400):
        ben = rnd.choice(list(UNITS))
        region = rnd.choice(["LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND"])
        people, cand = OrderedDict(), []
        flag = rnd.random() < 0.5
        born = rand_date(rnd, date(year - 55, 1, 1), date(year - 45, 1, 1))
        people["claimant"] = dict(born=born, is_claimant_or_partner=True, is_parent=flag)
        cand.append((pos(born), flag, True, ben in CHILD_ROUTE, ben in OLDER))
        if rnd.random() < 0.4:
            b, fl, inel = rand_date(rnd, date(year - 44, 1, 1), date(year - 24, 1, 1)), rnd.random() < 0.5, rnd.random() < 0.4
            people["partner"] = dict(born=b, is_claimant_or_partner=True, is_parent=fl, uc_is_ineligible_partner=inel)
            cand.append((pos(b), fl, True, ben in CHILD_ROUTE and not (ben[:2] == "UC" and inel), ben in OLDER))
        for k in range(rnd.choice([0, 1, 2, 3])):
            grown = rnd.random() < 0.5
            own = grown and rnd.random() < 0.5
            b = rand_date(rnd, date(year - 24, 1, 1), date(year - 21, 1, 1)) if grown else rand_date(rnd, date(year - 17, 5, 1), date(year - 14, 10, 1))
            fl = rnd.random() < 0.8
            people[f"d{k}"] = dict(born=b, is_parent=fl, income_support_reported=4000 if own else 0, current_education="NOT_IN_EDUCATION" if grown else "UPPER_SECONDARY")
            own_counts = own and year < 2026
            cand.append((pos(b), fl, False, own_counts or (not grown and ben in CHILD_ROUTE), own_counts or (not grown and ben in OLDER)))
        babies = []
        for j in range(rnd.randint(1, 3)):
            b = rand_date(rnd, date(year - 5, 4, 6), date(year, 10, 5))
            la = rnd.random() < 0.4
            loc = rnd.choice(["UNKNOWN", "IN_BENEFIT_UNIT", "ELSEWHERE"])
            due = b + timedelta(days=rnd.choice([0, 20, 70, -10])) if rnd.random() < 0.5 else None
            people[f"b{j}"] = dict(born=b, is_looked_after_by_local_authority=la, healthy_start_mother_location=loc, healthy_start_estimated_delivery_date=ymd(due) if due else 0)
            babies.append((f"b{j}", b, la, loc, due))
        order = list(people)
        rnd.shuffle(order)
        families.append(dict(people=OrderedDict((n, people[n]) for n in order), unit=UNITS[ben], region=region))
        others = [c for c in cand if c[1] and not c[2]]
        pool = others or [c for c in cand if c[1]] or [c for c in cand if c[2]]
        pool = [c for c in pool if c[3]]
        her = max(pool, key=lambda c: (c[0], c[4])) if pool else None
        facts.append((ben, region, her, babies))
    got = run(families, year, reform)
    bad, paid = [], 0
    for i, (ben, region, her, babies) in enumerate(facts):
        for name, b, la, loc, due in babies:
            covered = ben in CHILD_ROUTE and not la
            first = max(pos(b), start)
            child_end = min(pos(b) + 12 * p["child"], end)
            child = max(child_end - first, 0) if covered else 0
            mum = 0
            if her and (loc == "IN_BENEFIT_UNIT" or (loc == "UNKNOWN" and covered)):
                last = pos(b)
                if due and her[4]:
                    last = max(last, pos(due))
                last = min(last + 12 * p["first"], end)
                if p["mult"] < 1:
                    last = min(last, pos(b) + 12 * p["child"])
                mum = max(last - max(first, her[0] + 12 * p["mum"]), 0)
            want = max(child + mum * (p["mult"] - 1), 0) * 52 / 12 * rate * (region != "SCOTLAND")
            have = got[f"{name}_{i}"]
            paid += have > 0
            if abs(have - want) > 0.05:
                bad.append((round(have, 2), round(want, 2), ben, region, her, name, b, la, loc, due))
    print("paid", paid, "bad", len(bad))
    assert not bad, (len(bad), p, bad[:2])
    assert paid > 50 or rate == 0


def review_family(order=None, region="LONDON", flag_older=True, who="older"):
    people = OrderedDict(
        grandparent=dict(born=date(1974, 4, 6), is_claimant_or_partner=True),
        older=dict(born=date(2002, 4, 6), is_parent=flag_older, income_support_reported=5000 if who == "older" else 0),
        younger=dict(born=date(2007, 4, 6), is_parent=True, current_education="UPPER_SECONDARY", income_support_reported=5000 if who == "younger" else 0),
        baby=dict(born=date(2023, 4, 6), healthy_start_estimated_delivery_date=20230706),
    )
    return dict(people=OrderedDict((n, people[n]) for n in (order or people)), unit=UNITS["UC"], region=region)


def test_review_two_mothers_every_order_nation():
    fams = [(review_family(o, r), r) for o in itertools.permutations(["grandparent", "older", "younger", "baby"]) for r in ["LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND"]]
    got = run([f for f, _ in fams], 2024)
    for i, (_, r) in enumerate(fams):
        assert abs(got[f"baby_{i}"] - (0 if r == "SCOTLAND" else 221)) < 0.01, (r, got[f"baby_{i}"])
    got = run([review_family(flag_older=False), review_family(who="younger"), review_family(who="nobody")], 2024)
    assert [round(got[f"baby_{i}"], 2) for i in range(3)] == [221, 276.25, 221]


def test_review_two_mothers_as_a_plain_user_enters_it():
    """No zeros entered for anything: ages only."""
    y = 2024
    s = {"people": {"g": {"age": {y: 50}, "is_claimant_or_partner": {y: True}}, "o": {"age": {y: 22}, "is_claimant_or_partner": {y: False}, "is_parent": {y: True}, "income_support_reported": {y: 5000}},
                    "k": {"age": {y: 17}, "is_claimant_or_partner": {y: False}, "is_parent": {y: True}, "current_education": {y: "UPPER_SECONDARY"}},
                    "b": {"age": {y: 1}, "date_of_birth": {y: 20230406}, "healthy_start_estimated_delivery_date": {y: 20230706}}},
         "benunits": {"u": {"members": ["g", "o", "k", "b"], "universal_credit": {y: 1000}, "income_support": {y: 0}, "child_tax_credit": {y: 0}}},
         "households": {"h": {"members": ["g", "o", "k", "b"], "region": {y: "LONDON"}}}}
    sim = Simulation(situation=s)
    hs = sim.calculate("healthy_start_vouchers", y)
    out = {v: float(np.asarray(sim.calculate(v, y)).sum()) for v in ["healthy_start_vouchers_in_income", "gov_spending", "household_benefits", "hbai_benefits"]}
    print(list(hs), out)
    np.testing.assert_allclose(hs, [0, 0, 0, 221], atol=0.01)


@pytest.mark.parametrize("limit,mult,want", [(4, 2, 55.25), (1, 2, 55.25), (0, 2, 55.25), (1, 3, 110.5), (1, 1, 0), (1, 0.5, 0)])
def test_review_age_limit(limit, mult, want):
    f = dict(people=OrderedDict(m=dict(born=date(1994, 4, 6), is_claimant_or_partner=True),
             b=dict(born=date(2023, 4, 6), healthy_start_estimated_delivery_date=20230706, is_looked_after_by_local_authority=True, healthy_start_mother_location="IN_BENEFIT_UNIT")), unit=UNITS["IS"])
    reform = {PREFIX + "child_age_limit": {"2024": limit}, PREFIX + "higher_rate_multiplier": {"2024": mult}}
    assert abs(run([f], 2024, reform)["b_0"] - want) < 0.01


def test_body_example_and_looked_after():
    y = 2026
    for region in ["NORTH_WEST", "WALES", "NORTHERN_IRELAND"]:
        s = {"people": {"p": {"age": {y: 30}, "employment_income": {y: 0}}, "c": {"age": {y: 1}}},
             "benunits": {"u": {"members": ["p", "c"]}},
             "households": {"h": {"members": ["p", "c"], "region": {y: region}, "rent": {y: 0}, "council_tax": {y: 0}}}}
        sim = Simulation(situation=s)
        got = {v: round(float(np.asarray(sim.calculate(v, y)).sum()), 2) for v in ["universal_credit", "child_benefit", "healthy_start_vouchers"]}
        print(region, got)
        assert got == {"universal_credit": 8746.08, "child_benefit": 1406.60, "healthy_start_vouchers": 241.80}
    b = dict(born=date(2026, 4, 6))
    la = dict(b, is_looked_after_by_local_authority=True)
    m = dict(born=date(1996, 4, 6), is_claimant_or_partner=True)
    got = run([dict(people=OrderedDict(m=m, b=x), unit=UNITS["UC"]) for x in [la, dict(la, healthy_start_mother_location="IN_BENEFIT_UNIT"), b, dict(b, healthy_start_mother_location="ELSEWHERE")]], 2026)
    assert [round(got[f"b_{i}"], 2) for i in range(4)] == [0, 241.80, 483.60, 241.80]


def test_five_households_as_the_text_warns():
    y = 2026
    def awards(claim=None):
        s = {"people": {}, "benunits": {}, "households": {}}
        for i in range(5):
            m = [f"p{i}", f"c{i}"]
            s["people"][m[0]] = {"age": {y: 30}, "healthy_start_pregnancy_paid_weeks": {y: 20 * (i % 2)}}
            s["people"][m[1]] = {"age": {y: 1}}
            s["benunits"][f"u{i}"] = {"members": m, "universal_credit": {y: 1000}}
            if claim and i in claim:
                s["benunits"][f"u{i}"]["would_claim_healthy_start"] = {y: claim[i]}
            s["households"][f"h{i}"] = {"members": m, "region": {y: "LONDON"}}
        return np.round(np.asarray(Simulation(situation=s).calculate("healthy_start_vouchers", y), float).reshape(5, 2).sum(1), 2).tolist()
    full = [241.8, 334.8, 241.8, 334.8, 241.8]
    got = [awards(), awards({2: False}), awards({i: i != 2 for i in range(5)})]
    print(got)
    assert got == [full, [0] * 5, [241.8, 334.8, 0, 334.8, 241.8]]


def test_minimum_income_floor_counts():
    y = 2026
    s = {"people": {"p": {"age": {y: 30}, "self_employment_income": {y: 3000}}, "c": {"age": {y: 3}, "date_of_birth": {y: 20230406}}},
         "benunits": {"u": {"members": ["p", "c"]}}, "households": {"h": {"members": ["p", "c"], "region": {y: "LONDON"}}}}
    sim = Simulation(situation=s)
    out = {v: float(np.asarray(sim.calculate(v, y)).sum()) for v in ["universal_credit", "uc_minimum_income_floor", "uc_earned_income_before_work_allowance", "healthy_start_vouchers"]}
    print("E  ZZ MIF", out)
    over = out["uc_earned_income_before_work_allowance"] > 4896
    assert (out["healthy_start_vouchers"] == 0) == over, out


@pytest.mark.parametrize("ben", ["UC", "IS", "CTC_AT", "PC"])
def test_further_from_the_law_than_nothing(ben):
    """Every family has a known mother; flags are entered as the page says.
    Lists the kinds of family where the model is further from the law than £0."""
    year, rate = 2024, 4.25
    start = pos(date(year, 4, 6))
    end = start + 12
    kinds = {"claimant": (date(1974, 4, 6), "cop"), "partner": (date(1984, 4, 6), "cop"), "barred_partner": (date(1984, 4, 6), "barred"),
             "school17": (date(2007, 4, 6), "dep"), "school15": (date(2008, 7, 6), "dep"), "own_is": (date(2002, 4, 6), "own"), "no_award": (date(2001, 4, 6), "none")}
    fams, laws, tags = [], [], []
    for mother, sister, la, enter, early, second in itertools.product(list(kinds) + ["absent_father_claims", "absent_carer"], [None, "school17", "school15", "own_is", "no_award"], [False, True], [False, True], [False, True], [False, True]):
        if sister == mother:
            continue
        people = OrderedDict(claimant=dict(born=kinds["claimant"][0], is_claimant_or_partner=True, is_parent=mother in ("claimant", "absent_father_claims")))
        for w in {mother, sister} - {None, "claimant", "absent_father_claims", "absent_carer"}:
            b, k = kinds[w]
            people[w] = dict(born=b, is_parent=True, is_claimant_or_partner=k in ("cop", "barred"), uc_is_ineligible_partner=k == "barred",
                             current_education="UPPER_SECONDARY" if k == "dep" else "NOT_IN_EDUCATION", income_support_reported=4000 if k == "own" else 0)
        absent = mother.startswith("absent")
        born = date(2023, 4, 6) if second else date(2024, 4, 6)
        due = date(2023, 7, 6) if second else date(2024, 7, 6)
        people["b"] = dict(born=born, is_looked_after_by_local_authority=la, healthy_start_estimated_delivery_date=ymd(due) if early else 0,
                           healthy_start_mother_location=("ELSEWHERE" if absent else "IN_BENEFIT_UNIT") if enter else "UNKNOWN")
        child = 0 if la else 12
        mum = 0
        if not absent:
            b, k = kinds[mother]
            covered = {"cop": True, "barred": ben != "UC", "dep": True, "own": True, "none": False}[k]
            older = k == "own" or ben in OLDER
            last = pos(due) if early and older else pos(born)
            if covered:
                mum = max(min(last + 12, end) - max(start, pos(b) + 192), 0)
        if la and mother == "school15":
            child = 12  # (3)(f)(iii)
        fams.append(dict(people=people, unit=UNITS[ben]))
        laws.append((child + mum) * 52 / 12 * rate)
        tags.append((mother, sister, "la" if la else "", "entered" if enter else "", "early" if early else "", "second" if second else ""))
    got = run(fams, year)
    worse = [(t, round(got[f"b_{i}"], 2), round(l, 2)) for i, (t, l) in enumerate(zip(tags, laws)) if abs(got[f"b_{i}"] - l) > l + 0.01]
    exact = sum(abs(got[f"b_{i}"] - l) < 0.01 for i, l in enumerate(laws))
    print("E  ZZ", ben, "families", len(fams), "exact", exact, "further than 0:", len(worse))
    for w in worse:
        print("E  ZZ", w)
    raise AssertionError(f"listing only: {ben} families {len(fams)} exact {exact} further {len(worse)}: " + str([w for w in worse])[:300])
