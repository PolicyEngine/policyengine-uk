"""Throwaway comparison tables. Not for merging."""

import hashlib
import random
from collections import defaultdict

import numpy as np
import pytest
from policyengine_core.data import Dataset

from policyengine_uk import Simulation
from policyengine_uk.system import system

LISA = "lifetime_isa_withdrawals"
HOME = "lifetime_isa_withdrawals_towards_first_home"
WEEKS = "best_start_pregnancy_weeks"
FOOD = "best_start_foods_pregnancy_paid_weeks"
BABIES = "best_start_expected_babies"
CONF = "uc_is_in_pregnancy_or_post_confinement_period"
PAYE = "employment_income_tax_paid"
CC = "carers_allowance_care_charges"
NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST")


class Frame(Dataset):
    def __init__(self, data):
        self.data = data

    def load_dataset(self):
        return self.data


KINDS = (
    "ids none",
    "ids by year",
    "ids by month",
    "ids by year and month",
    "ids by year, entry in January",
    "ids by month, entry in January",
    "ids by year and January, entry in January",
    "ids by another month only",
    "ids by month, entry by year",
    "ids and entry by year",
)


def core_case(kind, r):
    first = r.choice([2020, 2023, 2026])
    year = first + r.randint(1, 4)
    month = r.randint(2, 12)
    n = r.randint(2, 6)
    base = r.choice([1, 1000, 10**9])
    pid = [base + i for i in range(n)]
    families = []
    left = list(range(n))
    while left:
        k = min(len(left), r.choice([1, 1, 2]))
        families.append(left[:k])
        left = left[k:]
    m = len(families)
    bid = [base * 2 + j for j in range(m)]
    fam_of = {i: j for j, f in enumerate(families) for i in f}
    F = str(first)
    data = {
        "person_id": {F: pid},
        "person_benunit_id": {F: [bid[fam_of[i]] for i in range(n)]},
        "person_household_id": {F: [bid[fam_of[i]] for i in range(n)]},
        "benunit_id": {F: bid},
        "household_id": {F: bid},
        "household_weight": {F: [1.0] * m},
        "region": {F: [r.choice(NATIONS) for _ in range(m)]},
        "council_tax": {F: [0] * m},
        "rent": {F: [0] * m},
        "tenure_type": {F: ["OWNED_OUTRIGHT"] * m},
        "age": {F: [25] * n},
    }
    january = "January" in kind
    mm = f"{year}-01" if january else f"{year}-{month:02d}"
    at = str(year) if kind.endswith("by year") and "entry" in kind else mm
    po, bo = list(range(n)), list(range(m))

    def give(key):
        p, b = po[:], bo[:]
        r.shuffle(p)
        r.shuffle(b)
        data["person_id"][key] = [pid[i] for i in p]
        data["benunit_id"][key] = [bid[j] for j in b]
        data["person_benunit_id"][key] = [bid[fam_of[i]] for i in p]
        data["person_household_id"][key] = [bid[fam_of[i]] for i in p]
        return p, b

    p, b = po, bo
    if kind in ("ids by year", "ids by year, entry in January", "ids and entry by year"):
        p, b = give(str(year))
    elif kind in ("ids by month", "ids by month, entry in January", "ids by month, entry by year"):
        p, b = give(mm)
    elif kind.startswith("ids by year and"):
        give(str(year))
        p, b = give(mm)
    elif kind == "ids by another month only":
        p, b = give(f"{year}-{13 - month if month != 1 and 13 - month != month else 1:02d}")
        p, b = po, bo
    took = [r.choice([0, 400, 8_000, 20_000]) for _ in range(n)]
    babies = [r.choice([1, 2, 3]) for _ in range(m)]
    data[LISA] = {at: [float(took[i]) for i in p]}
    data[BABIES] = {at: [babies[j] for j in b]}
    data[PAYE] = {at: [float(took[i]) / 100 for i in p]}
    if r.random() < 0.5:
        early = [r.choice([0, 4_000]) for _ in range(n)]
        data[LISA] = {F: [float(x) for x in early], **data[LISA]}
    else:
        early = [0] * n
    return data, first, year, took, babies, early


def test_core():
    lines = []
    for kind in KINDS:
        r = random.Random("s1" + kind)
        wrong = defaultdict(int)
        errors = defaultdict(int)
        cases = 9
        for _ in range(cases):
            data, first, year, took, babies, early = core_case(kind, r)
            try:
                s = Simulation(dataset=Frame(data))
                rate = {y: 0.2 if y == 2020 else 0.25 for y in range(first, year + 3)}
                charge = {
                    y: s.calculate("lifetime_isa_withdrawal_charge", y)
                    for y in rate
                }
            except Exception as e:  # noqa: BLE001
                errors[type(e).__name__ + ": " + str(e)[:70]] += 1
                continue
            for y in rate:
                want = took if y == year else early if y == first else [0] * len(took)
                if not np.allclose(charge[y], [w * rate[y] for w in want], atol=0.01):
                    wrong["entry year" if y == year else "other year"] += 1
                    break
            got = s.calculate(BABIES, year)
            if list(got) != babies:
                wrong["babies"] += 1
            if not (s.calculate(BABIES, year + 1) == 1).all():
                wrong["babies after"] += 1
            if not np.allclose(s.calculate(PAYE, year), [t / 100 for t in took]):
                wrong["tax paid"] += 1
        lines.append(f"{kind:45s} of {cases}: {dict(wrong)} {dict(errors)}")
    pytest.fail("CORE\n" + "\n".join(lines))


OUT = (
    "lifetime_isa_withdrawal_charge",
    "best_start_pregnancy_and_baby_payment",
    "best_start_foods",
    "universal_credit",
    "child_tax_credit",
    "working_tax_credit",
    "housing_benefit",
    "council_tax_benefit",
    "carers_allowance",
    "carer_support_payment",
    "income_tax",
    "household_net_income",
    "gov_balance",
)
DEFAULTS = {LISA: 0, HOME: 0, WEEKS: 0, FOOD: 0, CONF: False}


def homes(year, r, count):
    s = {"people": {}, "benunits": {}, "households": {}}
    kinds = []
    for h in range(count):
        members = []
        kind = []
        for f in range(r.choice([1, 1, 2])):
            names = []
            for a in range(r.choice([1, 2])):
                name = f"p{h}_{f}_{a}"
                me = {
                    "age": r.choice([19, 25, 34, 45, 59, 60, 70]),
                    "employment_income": r.choice([0, 0, 6_000, 14_000, 60_000]),
                }
                if r.random() < 0.3:
                    me |= {
                        "self_employment_income": r.choice([-1_000, 0, 4_000]),
                        "hours_worked": 1_900,
                        "employment_status": "FT_SELF_EMPLOYED",
                    }
                    if r.random() < 0.7:
                        me[CONF] = True
                        kind.append("exempt")
                if r.random() < 0.4:
                    me[LISA] = r.choice([-500, 0, 400, 8_000, 20_000])
                    me[HOME] = r.choice([-1, 0, me[LISA], 5_000])
                    if me[LISA] > 0:
                        kind.append("withdrawal")
                if r.random() < 0.3:
                    me[WEEKS] = r.choice([0, 23, 24, 26, 40])
                    me[FOOD] = r.choice([0, 1, 28])
                    if me[WEEKS] or me[FOOD]:
                        kind.append("pregnant")
                if r.random() < 0.2:
                    me |= {
                        "care_hours": r.choice([34, 35]),
                        "employment_income": r.choice([110, 150, 204, 260]) * 52,
                    }
                    charge = r.choice([0, 0, 20, 100, -5]) * 52
                    me[CC] = charge
                s["people"][name] = {k: {year: v} for k, v in me.items()}
                names.append(name)
            for c in range(r.choice([0, 0, 1, 3])):
                name = f"c{h}_{f}_{c}"
                s["people"][name] = {"age": {year: r.choice([0, 3, 9, 15])}}
                names.append(name)
            s["benunits"][f"b{h}_{f}"] = {
                "members": names,
                "would_claim_uc": {year: r.random() < 0.8},
                BABIES: {year: r.choice([0, 1, 2, 3])},
            }
            members += names
        s["households"][f"h{h}"] = {
            "members": members,
            "region": {year: r.choice(NATIONS)},
            "rent": {year: r.choice([0, 7_000])},
            "council_tax": {year: 1_200},
            "savings": {year: r.choice([0, 5_999, 16_000, 16_001])},
            "main_residential_property_purchased": {
                year: r.choice([0, 0, 450_000, 450_001])
            },
        }
        kinds.append("+".join(sorted(set(kind))) or "none")
    return s, kinds


def digest(x):
    return hashlib.sha256(np.round(x, 1).astype("float64").tobytes()).hexdigest()[:8]


def to_home(s, name, y):
    return np.asarray(s.calculate(name, y, map_to="household"), dtype=float)


REFORM = {
    "gov.hmrc.isa.lifetime.withdrawal_charge": {"2015-01-01.2100-12-31": 0.1},
    "gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2015-01-01.2100-12-31": 13_000},
}


@pytest.mark.parametrize("start", (2015, 2017, 2020, 2024, 2026))
def test_homes(start):
    r = random.Random(f"s1-{start}")
    raw, kinds = homes(start, r, 60)
    years = range(start, start + 4)

    def full():
        s = {k: {n: dict(v) for n, v in t.items()} for k, t in raw.items()}
        for name, person in s["people"].items():
            for k, d in DEFAULTS.items():
                person[k] = {**{y: d for y in years}, **person.get(k, {})}
        for b in s["benunits"].values():
            b[BABIES] = {**{y: 1 for y in years}, **b[BABIES]}
        return s

    lines = []
    for label, reform in (("law", None), ("reform", REFORM)):
        a = Simulation(situation=raw, reform=reform)
        b = Simulation(situation=full(), reform=reform)
        table = defaultdict(lambda: [0, 0.0, 0.0])
        seen = []
        for y in years:
            for name in OUT:
                x, z = to_home(a, name, y), to_home(b, name, y)
                seen.append(z)
                if y == start:
                    seen.append(x)
                gap = x - z
                for h in np.flatnonzero(np.abs(gap) > 0.05):
                    t = table[name, kinds[h]]
                    t[0] += 1
                    t[1] = min(t[1], gap[h])
                    t[2] = max(t[2], gap[h])
        total = defaultdict(lambda: [0, 0.0, 0.0])
        for (name, kind), (n, lo, hi) in table.items():
            t = total[name]
            t[0] += n
            t[1], t[2] = min(t[1], lo), max(t[2], hi)
        lines.append(
            f"{start} {label} digest {digest(np.concatenate(seen))} "
            f"blank!=nothing {sum(t[0] for t in table.values())} "
            + "; ".join(f"{n} {c} {lo:.0f}..{hi:.0f}" for n, (c, lo, hi) in total.items())
        )
        care = a.calculate(CC, start + 1)
        lines.append(f"   care charges {start + 1}: {digest(care)} sum {care.sum():.0f} of {a.calculate(CC, start).sum():.0f}")
    pytest.fail(f"HOMES kinds { {k: kinds.count(k) for k in sorted(set(kinds))} }\n" + "\n".join(lines))


def test_inputs():
    from policyengine_uk.data import economic_assumptions as e

    plain = sorted(n for n, v in system.variables.items() if v.is_input_variable())
    facts = getattr(e, "ONE_YEAR_FACTS", frozenset())
    pytest.fail(
        f"INPUTS plain {len(plain)} sha {hashlib.sha256(' '.join(plain).encode()).hexdigest()[:8]} "
        f"year-specific {len(e.YEAR_SPECIFIC_INPUTS)} facts {len(facts)} others {len(e.YEAR_SPECIFIC_INPUTS - facts)}"
    )
