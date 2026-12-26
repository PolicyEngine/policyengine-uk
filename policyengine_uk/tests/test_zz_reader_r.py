"""Throwaway tables. Not for merging."""
import logging, random
from collections import defaultdict
import numpy as np
import pytest
from policyengine_core.data import Dataset
from policyengine_uk import Simulation
from policyengine_uk.data.economic_assumptions import ONE_YEAR_FACTS
from policyengine_uk.system import system
logging.disable(logging.WARNING)
FACTS = sorted(ONE_YEAR_FACTS)


class Frame(Dataset):
    def __init__(self, data):
        self.data = data

    def load_dataset(self):
        return self.data


def test_core():
    """Each fact entered for a later year of a Core dataset, rows reordered."""
    r = random.Random("core")
    bad = defaultdict(lambda: defaultdict(int))
    cases = 25
    for _ in range(cases):
        first = r.choice([2020, 2023, 2026])
        year = first + r.randint(1, 4)
        n = r.randint(3, 6)
        base = r.choice([1, 10**6, 10**9])
        fam = sorted(r.randrange(3) for _ in range(n))
        used = sorted(set(fam))
        pid = [base + i for i in range(n)]
        bid = [2 * base + j for j in used]
        m = len(bid)
        F, Y = str(first), str(year)
        po, bo = r.sample(range(n), n), r.sample(range(m), m)
        own = [bid[used.index(f)] for f in fam]
        data = {
            "person_id": {F: pid, Y: [pid[i] for i in po]},
            "person_benunit_id": {F: own, Y: [own[i] for i in po]},
            "person_household_id": {F: own, Y: [own[i] for i in po]},
            "benunit_id": {F: bid, Y: [bid[j] for j in bo]},
            "household_id": {F: bid},
            "household_weight": {F: [1.0] * m},
            "region": {F: ["LONDON"] * m},
            "council_tax": {F: [0] * m},
            "rent": {F: [0] * m},
            "tenure_type": {F: ["OWNED_OUTRIGHT"] * m},
            "age": {F: [25] * n},
        }
        want = {}
        for name in FACTS:
            v = system.variables[name]
            size, order = (m, bo) if v.entity.key == "benunit" else (n, po)
            x = [r.random() < 0.5 if v.value_type is bool else r.choice([0, 2, 28]) for _ in range(size)]
            want[name] = x
            data[name] = {Y: [x[i] for i in order]}
        s = Simulation(dataset=Frame(data))
        for name in FACTS:
            d = system.variables[name].default_value
            if not np.array_equal(s.calculate(name, year), want[name]):
                bad[name]["entry year"] += 1
            if not (s.calculate(name, year + 1) == d).all():
                bad[name]["year after"] += 1
            if not (s.calculate(name, first) == d).all():
                bad[name]["first year"] += 1
    pytest.fail(f"CORE {cases} datasets, {len(FACTS)} inputs; wrong {len(bad)}: " + " ".join(f"{k[:22]}{list(v.values())}" for k, v in sorted(bad.items())), pytrace=False)



def trader(y, p=4_000, **k): return {"age": {y: 35}, "self_employment_income": {y: p}, "hours_worked": {y: 1_900}, "employment_status": {y: "FT_SELF_EMPLOYED"}, **k}


def single(y, person, names, years, region="LONDON", rent=0, ct=0, reform=None):
    sim = Simulation(situation={"people": {"a": person}, "benunits": {"b": {"members": ["a"], "would_claim_uc": {y: True}}}, "households": {"h": {"members": ["a"], "region": {y: region}, "rent": {y: rent}, "council_tax": {y: ct}}}}, reform=reform)
    return {v[:14]: [round(float(np.sum(sim.calculate(v, k))), 2) for k in years] for v in names}


def test_more():
    L = []; UP = "uc_is_in_startup_period"; FO = "uc_is_responsible_foster_parent_of_child_under_one"; PL = "uc_is_foster_parent_or_new_friend_or_family_carer"
    N = ("universal_credit", "cost_of_living_means_tested_payment", "council_tax_benefit", "warm_home_discount", "household_net_income")
    st = {"age": {2026: 25}, "current_education": {2026: "TERTIARY"}, "is_in_full_time_education": {2026: True}}
    for y in (2020, 2021, 2022):
        L.append(f"startup {y} ct1500: {single(y, trader(y, **{UP: {y: True}}), N, range(2020 if y < 2022 else 2021, 2025) if y == 2020 else range(y, 2025), ct=1_500)}")
    L.append(f"student infant only {single(2026, {**st, FO: {2026: True}}, N[:1], (2026, 2027, 2028))}")
    L.append(f"student both 2026 {single(2026, {**st, FO: {2026: True}, PL: {2026: True}}, N[:1], (2026, 2027, 2028))}")
    L.append(f"student infant then placement {single(2026, {**st, FO: {2026: True}, PL: {2027: True}}, N[:1], (2026, 2027, 2028))}")
    L.append(f"trader infant only {single(2026, trader(2026, **{FO: {2026: True}}), N[:1], (2026, 2027, 2028))}")
    L.append(f"trader infant then placement {single(2026, trader(2026, **{FO: {2026: True}, PL: {2027: True}}), N[:1], (2026, 2027, 2028))}")
    A = {"gov.treasury.cost_of_living_support.means_tested_households.amount": {"2015-01-01.2100-12-31": 0}}
    L.append(f"amount 0, ended {single(2022, trader(2022, **{UP: {2022: True}}), N[1:2], (2022, 2023), reform=A)}")
    L.append(f"amount 0, poor in 2023 only {single(2022, {'age': {2022: 35}, UP: {2022: True}, 'employment_income': {2022: 40_000, 2023: 0}}, N[1:2], (2022, 2023), reform=A)}")
    pytest.fail("\n".join(x[:390] for x in L), pytrace=False)
