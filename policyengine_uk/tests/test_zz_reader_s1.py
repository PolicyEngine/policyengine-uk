"""Throwaway comparison tables. Not for merging."""

import hashlib
import random
from collections import defaultdict

import numpy as np
import pandas as pd
import pytest
from policyengine_core.data import Dataset

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.system import system

NATIONS = ("LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
TFC = "tax_free_childcare_"
FLAGS = {
    "3291 exempt": ("uc_is_in_pregnancy_or_post_confinement_period",),
    "3321 uc start-up": ("uc_is_in_startup_period",),
    "3321 adopter": ("uc_is_adopter_in_first_year",),
    "3321 foster": ("uc_is_responsible_foster_parent_of_child_under_one",),
    "3321 tfc start-up": (TFC + "self_employment_start_up_period",),
    "3321 absence": (TFC + "qualifying_temporary_absence", TFC + "on_adoption_leave", TFC + "on_qualifying_leave", TFC + "on_shared_parental_leave"),
    "3321 carers leave": (TFC + "on_carers_leave",),
}
LISA, HOME = "lifetime_isa_withdrawals", "lifetime_isa_withdrawals_towards_first_home"
WEEKS, FOOD, BABIES = "best_start_pregnancy_weeks", "best_start_foods_pregnancy_paid_weeks", "best_start_expected_babies"
TERMINAL, EXTENSION = "is_before_child_benefit_terminal_date", "is_in_child_benefit_extension_period"
COSTS = "travel_grant_eligible_expenses"
SMP, SPP, MA, GRANT = "statutory_maternity_pay", "statutory_paternity_pay", "maternity_allowance_reported", "ssmg_reported"
SECOND, SHOP, BOUGHT = "additional_residential_property_purchased", "non_residential_property_purchased", "property_purchased"
PERSON = {
    **{n: False for names in FLAGS.values() for n in names},
    LISA: 0, HOME: 0, WEEKS: 0, FOOD: 0, TERMINAL: False, EXTENSION: False, COSTS: 0,
    SMP: 0, SPP: 0, MA: 0, GRANT: 0, SMP + "_weeks": -1, SPP + "_weeks": -1,
}
HOUSE = {SECOND: 0, SHOP: 0, BOUGHT: False}
FACTS = sorted(set(PERSON) - {SMP, SPP, MA, GRANT, SMP + "_weeks", SPP + "_weeks"}) + [BABIES]
OUT = (
    "tax_free_childcare", "extended_childcare_entitlement", "child_benefit", "travel_grant",
    "lifetime_isa_withdrawal_charge", "best_start_pregnancy_and_baby_payment", "best_start_foods",
    "ssmg", "maternity_allowance", SMP, SPP, "universal_credit", "child_tax_credit", "working_tax_credit",
    "housing_benefit", "council_tax_benefit", "pension_credit", "income_tax", "national_insurance",
    "stamp_duty_land_tax", "land_and_buildings_transaction_tax", "land_transaction_tax",
    "household_net_income", "gov_balance",
)
ADULT_KINDS = [*FLAGS, "3291 withdrawal", "3291 pregnant", "3323 travel", "3332 smp", "3332 spp", "3332 ma", "3332 grant"]


def homes(year, r, count):
    s = {"people": {}, "benunits": {}, "households": {}}
    kinds = []
    for h in range(count):
        members, kind = [], set()
        plain = h % 5 == 0
        for f in range(r.choice([1, 1, 2])):
            names = []
            for a in range(r.choice([1, 2])):
                me = {
                    "age": r.choice([19, 20, 25, 35, 45, 59, 60, 67]),
                    "employment_income": r.choice([0, 0, 3_000, 9_000, 30_000, 95_000, 100_000]),
                }
                if r.random() < 0.4:
                    me |= {"self_employment_income": r.choice([-1_000, 0, 1, 4_000, 9_000]), "hours_worked": 1_900, "employment_status": "FT_SELF_EMPLOYED", "employment_income": 0}
                elif r.random() < 0.2:
                    me |= {"current_education": "TERTIARY", "employment_income": 0}
                me |= {"would_claim_travel_grant": True, "travel_grant_household_income": r.choice([0, 39_796, 39_797]), "travel_grant_income_assessed_support": True, r.choice(["travel_grant_abroad_placement", "travel_grant_clinical_placement"]): True}
                for k in [] if plain else r.sample(ADULT_KINDS, r.choice([0, 1, 1, 2])):
                    was = dict(me)
                    if k in FLAGS:
                        me |= {n: True for n in FLAGS[k]}
                    elif k == "3291 withdrawal":
                        me[LISA] = r.choice([-500, 0, 8_000, 20_000])
                        me[HOME] = r.choice([-1, 0, 5_000])
                    elif k == "3291 pregnant":
                        me[WEEKS], me[FOOD] = r.choice([0, 23, 24, 40]), r.choice([0, 1, 28])
                    elif k == "3323 travel":
                        me[COSTS] = r.choice([-50, 0, 302.99, 303, 303.01, 2_000, 9_000])
                    elif k == "3332 smp":
                        me[SMP] = r.choice([-50, 0, 1_840.30, 7_000])
                        if r.random() < 0.5:
                            me[SMP + "_weeks"] = r.choice([-1, 0, 10, 39])
                    elif k == "3332 spp":
                        me[SPP] = r.choice([0, 374.36])
                        if r.random() < 0.5:
                            me[SPP + "_weeks"] = r.choice([-1, 0, 2])
                    elif k == "3332 ma":
                        me[MA] = r.choice([0, 7_000])
                    elif k == "3332 grant":
                        me[GRANT] = r.choice([0, 500])
                    if any(n in PERSON and v != PERSON[n] for n, v in me.items() if n not in was):
                        kind.add(k)
                name = f"p{h}_{f}_{a}"
                s["people"][name] = {k: {year: v} for k, v in me.items()}
                for k in ("travel_grant_household_income",):
                    s["people"][name][k] = {y: me[k] for y in range(year, year + 3)}
                names.append(name)
            for c in range(r.choice([0, 1, 1, 2, 3])):
                name = f"c{h}_{f}_{c}"
                age = r.choice([0, 1, 2, 3, 9, 15, 16, 17, 18, 19])
                child = {"age": age, "childcare_expenses": 5_000 if age < 11 else 0}
                if age > 15:
                    child["current_education"] = "NOT_IN_EDUCATION"
                    if not plain and r.random() < 0.7:
                        child[r.choice([TERMINAL, EXTENSION])] = True
                        kind.add("3322 leaver")
                s["people"][name] = {k: {year: v} for k, v in child.items()}
                names.append(name)
            s["benunits"][f"b{h}_{f}"] = {
                "members": names,
                "would_claim_uc": {year: r.random() < 0.7},
                "would_claim_tfc": {year: True},
                "would_claim_child_benefit": {year: True},
                BABIES: {year: 1 if plain else r.choice([0, 1, 2, 3])},
            }
            members += names
        house = {}
        if not plain and r.random() < 0.3:
            house = r.choice([{SECOND: r.choice([39_999.99, 40_000, 300_000])}, {SHOP: 400_000}, {BOUGHT: True}, {SECOND: 0, BOUGHT: False}])
            if any(house.values()):
                kind.add("3332 purchase")
        s["households"][f"h{h}"] = {
            "members": members,
            "region": {year: r.choice(NATIONS)},
            "rent": {year: r.choice([0, 7_000])},
            "council_tax": {year: 1_200},
            "savings": {year: r.choice([0, 5_999, 16_000, 16_001])},
            "main_residence_value": {year: r.choice([0, 300_000, 450_000, 450_001])},
            **{k: {year: v} for k, v in house.items()},
        }
        kinds.append("+".join(sorted(kind)) or "none")
    return s, kinds


def digest(x):
    return hashlib.sha256((np.round(np.asarray(x, dtype="float64"), 1) + 0.0).tobytes()).hexdigest()[:8]


REFORM = {
    "gov.hmrc.isa.lifetime.withdrawal_charge": {"2015-01-01.2100-12-31": 0.1},
    "gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2015-01-01.2100-12-31": 13_000},
}


@pytest.mark.parametrize("start", range(2015, 2027))
def test_homes(start):
    r = random.Random(f"stack-{start}")
    raw, kinds = homes(start, r, 30)
    years = range(start, start + 3)

    def later(entered):
        s = {k: {n: dict(v) for n, v in t.items()} for k, t in raw.items()}
        for table, defaults in (("people", PERSON), ("benunits", {BABIES: 1}), ("households", HOUSE)):
            for item in s[table].values():
                for k, d in defaults.items():
                    first = item.get(k, {start: d})[start]
                    item[k] = {start: first, **{y: first if entered else d for y in years[1:]}}
        return s

    lines, by = [], []
    none = np.array([k == "none" for k in kinds])

    def read(sim):
        return {(n, y): np.asarray(sim.calculate(n, y, map_to="household"), dtype=float) for y in years for n in OUT}

    for label, reform in (("law", None), ("reform", REFORM)):
        blank = read(Simulation(situation=raw, reform=reform))
        nothing = read(Simulation(situation=later(False), reform=reform))
        every = read(Simulation(situation=later(True), reform=reform)) if reform is None else {}
        table = defaultdict(lambda: [0, 0.0, 0.0])
        for (n, y), x in blank.items():
            gap = x - nothing[n, y]
            for h in np.flatnonzero(np.abs(gap) > 0.05):
                t = table[kinds[h], n]
                t[0] += 1
                t[1], t[2] = min(t[1], gap[h]), max(t[2], gap[h])
        lines.append(
            f"{label}: none {digest(np.concatenate([x[none] for x in blank.values()]))} "
            f"first {digest(np.concatenate([x for (n, y), x in blank.items() if y == start]))} "
            f"nothing {digest(np.concatenate(list(nothing.values())))} "
            f"every {digest(np.concatenate(list(every.values()))) if every else '-'} "
            f"blank!=nothing {sum(t[0] for t in table.values())} cells"
        )
        if label == "law":
            for (kind, n), (c, lo, hi) in table.items():
                if "+" not in kind and n in ("household_net_income", "gov_balance"):
                    by.append(f"{kind[2:16]}{'' if n[0] == 'h' else '(gov)'} {lo:.0f}..{hi:.0f}")
            moved = {k for k, _ in table}
            unused = [n[:12] for n in OUT if not any(np.any(blank[n, y]) for y in years)]
    pytest.fail(f"HOMES {start} n {len(kinds)} none {int(none.sum())} moved {sum(k in moved for k in kinds)}; {' | '.join(lines)}; zero {unused}\n   {'; '.join(sorted(by))[:380]}", pytrace=False)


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
    pytest.fail(f"CORE {cases} datasets, {len(FACTS)} facts; wrong {len(bad)}: " + " ".join(f"{k[:22]}{list(v.values())}" for k, v in sorted(bad.items())), pytrace=False)


def test_frame():
    """A one-year dataset with the amounts surveys report: compare the digests."""
    r = random.Random("frame")
    n = 60
    person = pd.DataFrame(
        {
            "person_id": range(1, n + 1), "person_benunit_id": range(1, n + 1), "person_household_id": range(1, n + 1),
            "age": [r.choice([20, 35, 45]) for _ in range(n)],
            "employment_income": [float(r.choice([0, 9_000, 30_000, 98_000])) for _ in range(n)],
            SMP: [float(r.choice([0, 0, 7_000])) for _ in range(n)], SPP: [float(r.choice([0, 374.36])) for _ in range(n)],
            SMP + "_weeks": [float(r.choice([-1, 30])) for _ in range(n)], SPP + "_weeks": [float(r.choice([-1, 2])) for _ in range(n)],
            MA: [float(r.choice([0, 0, 6_000])) for _ in range(n)], GRANT: [float(r.choice([0, 500])) for _ in range(n)],
        }
    )
    household = pd.DataFrame(
        {
            "household_id": range(1, n + 1), "household_weight": 1.0, "region": [r.choice(NATIONS) for _ in range(n)],
            "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0, "main_residence_value": 300_000.0,
            SECOND: [float(r.choice([0, 300_000])) for _ in range(n)], SHOP: [float(r.choice([0, 400_000])) for _ in range(n)],
            BOUGHT: [r.random() < 0.3 for _ in range(n)],
        }
    )
    s = Simulation(dataset=UKSingleYearDataset(person=person, benunit=pd.DataFrame({"benunit_id": range(1, n + 1)}), household=household, fiscal_year=2024))
    lines = []
    for y in (2024, 2025, 2027, 2034):
        got = [np.asarray(s.calculate(k, y, map_to="household"), dtype=float) for k in OUT + ("tax_credits_current_year_income",)]
        lines.append(f"FRAME {y} {digest(np.concatenate(got))} smp {got[OUT.index(SMP)].sum():.0f} sdlt {got[OUT.index('stamp_duty_land_tax')].sum():.0f}")
    pytest.fail(" | ".join(lines), pytrace=False)


def one(people, year, region="LONDON", benunit=None, house=None, reads=(), years=(), all_years=()):
    s = {"people": {}, "benunits": {"b": {"members": list(people), **{k: {year: v} for k, v in (benunit or {}).items()}}}, "households": {"h": {"members": list(people), "region": {year: region}, "rent": {year: 0}, **{k: v for k, v in (house or {}).items()}}}}
    for n, p in people.items():
        s["people"][n] = {k: ({y: v for y in years} if k in all_years else {year: v}) for k, v in p.items()}
    sim = Simulation(situation=s)
    return {v: [round(float(np.sum(sim.calculate(v, y))), 2) for y in years] for v in reads}


def test_examples():
    L = []

    def show(name, *a, **k):
        try:
            L.append(f"EX {name}: {one(*a, **k)}")
        except Exception as e:  # noqa: BLE001
            L.append(f"EX {name}: {type(e).__name__} {str(e)[:150]}")

    trader = {"age": 35, "self_employment_income": 4_000, "hours_worked": 1_900, "employment_status": "FT_SELF_EMPLOYED"}
    Y = (2026, 2027, 2028)
    net = "household_net_income"
    show("3321 trader", {"a": trader | {"uc_is_in_startup_period": True}}, 2026, reads=("universal_credit", net), years=Y)
    show("3321 student foster", {"a": {"age": 25, "current_education": "TERTIARY", "uc_is_responsible_foster_parent_of_child_under_one": True}}, 2026, reads=("universal_credit", net), years=Y)
    show("3321 parent tfc start-up", {"a": trader | {TFC + "self_employment_start_up_period": True}, "c": {"age": 2, "childcare_expenses": 5_000}}, 2026, benunit={"would_claim_tfc": True, "would_claim_uc": False}, reads=("tax_free_childcare", "extended_childcare_entitlement", net), years=Y, all_years=("childcare_expenses",))
    show("3322 leaver", {"a": {"age": 45}, "b": {"age": 45}, "c": {"age": 18, "current_education": "NOT_IN_EDUCATION", TERMINAL: True}}, 2025, benunit={"would_claim_child_benefit": True}, reads=("child_benefit",), years=(2025, 2026, 2027))
    show("3323 student", {"a": {"age": 20, "would_claim_travel_grant": True, "travel_grant_household_income": 0, "travel_grant_income_assessed_support": True, "travel_grant_abroad_placement": True, COSTS: 2_000}}, 2025, reads=("travel_grant",), years=(2025, 2026, 2027), all_years=("travel_grant_household_income",))
    for label, extra in (("smp", {SMP: 7_000}), ("nothing", {}), ("spp", {SPP: 390}), ("grant", {GRANT: 500}), ("ma", {MA: 7_000})):
        for wage in (30_000, 0) if label in ("ma", "nothing") else (30_000,):
            show(f"3332 {label} wage {wage}", {"m": {"age": 35, "employment_income": wage, **extra}, "c": {"age": 0}}, 2026, reads=(net, "universal_credit", "gov_balance"), years=Y)
    for label, extra in (("smp", {SMP: 7_000}), ("nothing", {})):
        show(f"3332 couple {label}", {"m": {"age": 35, "employment_income": 95_000, **extra}, "f": {"age": 35, "employment_income": 30_000}, "c": {"age": 3, "childcare_expenses": 15_000}}, 2026, reads=(net, "tax_free_childcare", "extended_childcare_entitlement"), years=Y)
    show("3332 weeks", {"m": {"age": 35, SMP: 3_000, SMP + "_weeks": 30}, "c": {"age": 1}}, 2023, reads=("tax_credits_current_year_income",), years=(2023, 2024))
    for period in ("2026", "2026-01", "2026-06", "year:2026-01-15", "month:2026-01-15", "year:2026-01-15:2", "2026-04"):
        show(f"3332 purchase {period}", {"a": {"age": 40}}, 2026, house={SECOND: {period: 300_000}}, reads=("stamp_duty_land_tax",), years=(2025, 2026, 2027, 2028))
    show("3332 purchase 2026 and year:2026-01-15", {"a": {"age": 40}}, 2026, house={SECOND: {"2026": 200_000, "year:2026-01-15": 300_000}}, reads=("stamp_duty_land_tax",), years=(2025, 2026, 2027))
    show("3332 smp year:2026-01-15", {"a": {"age": 40}}, 2026, house={}, reads=(SMP,), years=(2026,))
    text, row = [], ""
    for x in L:
        x = x.replace("household_net_income", "net").replace("universal_credit", "uc").replace("stamp_duty_land_tax", "sdlt").replace("EX ", "", 1)
        if len(row) + len(x) > 370:
            text.append(row)
            row = ""
        row += x + " | "
    pytest.fail("EXAMPLES\n" + "\n".join([*text, row]), pytrace=False)


def test_inputs():
    from policyengine_uk.data import economic_assumptions as e

    plain = {n for n, v in system.variables.items() if v.is_input_variable()}
    facts = getattr(e, "ONE_YEAR_FACTS", frozenset())
    home = getattr(e, "HOUSEHOLD_YEAR_SPECIFIC_INPUTS", frozenset())
    pytest.fail(f"INPUTS plain {len(plain)} specific {len(e.YEAR_SPECIFIC_INPUTS)} facts {len(facts)} household {len(home)} not plain among facts {sorted(facts - plain)} others {len(e.YEAR_SPECIFIC_INPUTS - facts)} {[x[-14:] for x in sorted(e.YEAR_SPECIFIC_INPUTS - facts)]}", pytrace=False)
