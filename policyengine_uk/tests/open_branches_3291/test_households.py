"""Made-up households for the branches of #3291 that no run had reached.

Each case gives the model's answers. The law's amounts are worked out elsewhere.
A throwaway file: it asserts nothing about the amounts.
"""

import json
import os

try:
    import pytest
except ImportError:  # reading the cases without pytest
    pytest = None

YEARS = [2023, 2024, 2025, 2026]
WD = "lifetime_isa_withdrawals"
HOME = "lifetime_isa_withdrawals_towards_first_home"
BABIES = "best_start_expected_babies"
PREG = "best_start_pregnancy_weeks"
FOOD = "best_start_foods_pregnancy_paid_weeks"
CONF = "uc_is_in_pregnancy_or_post_confinement_period"
CARER = "uc_is_responsible_carer"
CHARGE = "lifetime_isa_withdrawal_charge"
BABY_PAYMENT = "best_start_pregnancy_and_baby_payment"
VALUES = {
    WD: {"a": 20_000, "b": 8_000, "z": 0},
    HOME: {"a": 12_000, "b": 5_000, "z": 0},
    BABIES: {"a": 3, "b": 2, "z": 1},
    PREG: {"a": 30, "b": 12, "z": 0},
    FOOD: {"a": 28, "b": 10, "z": 0},
    CONF: {"a": True, "b": False, "z": False},
}
RESULT = {
    WD: CHARGE,
    HOME: CHARGE,
    BABIES: BABY_PAYMENT,
    PREG: BABY_PAYMENT,
    FOOD: "best_start_foods",
    CONF: "universal_credit",
}

# name: (entries in the order given, what is true in each year, which year has
# two entries that contradict each other)
MONTHS_2025 = [(f"2025-{m:02d}", "a") for m in range(1, 13)]
PATTERNS = {
    "nothing": ([], "----", None),
    "zero-only": ([("2024", "z")], "----", None),
    "one-year": ([("2024", "a")], "-a--", None),
    "gap": ([("2023", "a"), ("2025", "b")], "a-b-", None),
    "gap-zero": ([("2023", "a"), ("2025", "z")], "a---", None),
    "two-years": ([("year:2024:2", "a")], "-aa-", None),
    "first-half-own": ([("year:2024:2", "a"), ("2024", "b")], "-ba-", None),
    "second-half-own": ([("year:2024:2", "a"), ("2025", "b")], "-ab-", None),
    "second-half-zero": ([("year:2024:2", "a"), ("2025", "z")], "-a--", None),
    "first-half-zero": ([("year:2024:2", "a"), ("2024", "z")], "--a-", None),
    "year-after": ([("year:2024:2", "a"), ("2026", "b")], "-aab", None),
    "middle-own": ([("year:2023:3", "a"), ("2024", "b")], "aba-", None),
    "middle-zero": ([("year:2023:3", "a"), ("2024", "z")], "a-a-", None),
    "four-years-last-own": ([("year:2023:4", "a"), ("2026", "b")], "aaab", None),
    "zero-span-one-own": ([("year:2023:4", "z"), ("2025", "a")], "--a-", None),
    "adjacent": ([("year:2023:2", "a"), ("year:2025:2", "b")], "aabb", None),
    "overlap-same": ([("year:2023:2", "a"), ("year:2024:2", "a")], "aaa-", None),
    "overlap-differ": ([("year:2023:2", "a"), ("year:2024:2", "b")], "abb-", 2024),
    "nested-same-start": (
        [("year:2023:3", "a"), ("year:2023:2", "b")],
        "bba-",
        2023,
    ),
    "month": ([("2024-05", "a")], "-a--", None),
    "month-after-year": ([("2024", "a"), ("2025-05", "b")], "-ab-", None),
    "month-zero-after-year": ([("2024", "a"), ("2025-05", "z")], "-a--", None),
    "month-in-span": ([("year:2024:2", "a"), ("2025-07", "b")], "-ab-", None),
    "month-zero-in-span": ([("year:2024:2", "a"), ("2025-07", "z")], "-a--", None),
    "month-and-its-year": ([("2025", "a"), ("2025-07", "a")], "--a-", None),
    "month-against-year": ([("2025", "a"), ("2025-07", "b")], "--a-", 2025),
    "january-against-year": ([("2025", "a"), ("2025-01", "b")], "--a-", 2025),
    "two-months": ([("2024-05", "a"), ("2024-09", "b")], "-b--", 2024),
    "twelve-months": ([("2024", "b")] + MONTHS_2025, "-ba-", None),
    "tax-year": ([("year:2024-04", "a")], "-a--", None),
    "tax-years": ([("year:2024-04", "a"), ("year:2025-04", "b")], "-ab-", None),
    "tax-year-then-year": ([("year:2024-04", "a"), ("2025", "b")], "-ab-", None),
    "two-tax-years-one-own": (
        [("year:2024-04:2", "a"), ("2025", "b")],
        "-ab-",
        None,
    ),
    "24-months": ([("month:2024-01:24", "a")], "-aa-", None),
    "24-months-own": ([("month:2024-01:24", "a"), ("2025", "b")], "-ab-", None),
    "12-months-from-april": ([("month:2024-04:12", "a")], "-a--", None),
    "3-months": ([("month:2024-04:3", "a"), ("2025", "b")], "-ab-", None),
    "always-but-one": ([("ETERNITY", "a"), ("2025", "z")], "aa-a", None),
    "day": ([("2024-05-10", "a")], "-a--", None),
    "day-after-year": ([("2024", "a"), ("2025-05-10", "b")], "-ab-", None),
}


def every(value, years=YEARS):
    return {str(year): value for year in years}


def entries(pattern, name, backwards):
    given, _, _ = PATTERNS[pattern]
    given = given[::-1] if backwards else given
    return {period: VALUES[name][symbol] for period, symbol in given}


def family(tag, name, given, reform=False):
    """One adult alone, for whom `given` is the entry of `name`."""
    person = {"age": every(30)}
    benunit = {"would_claim_uc": every(True)}
    home = {
        "region": every("WALES" if name in (WD, HOME, CONF) else "SCOTLAND"),
        "rent": every(0),
        "council_tax": every(0),
    }
    if name == HOME:
        # Savings paid out for one purchase at exchange and at completion.
        person |= {
            WD: every(20_000),
            "lifetime_isa_first_time_buyer": every(True),
            "lifetime_isa_months_since_first_payment": every(24),
        }
        home |= {
            "main_residential_property_purchased": every(240_000),
            "main_residential_property_purchased_is_in_uk": every(True),
            "main_residential_property_purchased_with_mortgage": every(True),
        }
    if name == BABIES:
        person[PREG] = every(26)
    if name == CONF:
        person |= {
            "self_employment_income": every(4_000),
            "hours_worked": every(1_900),
            "employment_status": every("FT_SELF_EMPLOYED"),
        }
    if given:
        (benunit if name == BABIES else person)[name] = given
    return tag, person, benunit, home


def joined(families):
    situation = {"people": {}, "benunits": {}, "households": {}}
    for tag, person, benunit, home in families:
        situation["people"][tag] = person
        situation["benunits"]["f " + tag] = {"members": [tag], **benunit}
        situation["households"]["h " + tag] = {"members": [tag], **home}
    return situation


def couple(
    *,
    years=(2024, 2025, 2026),
    first=None,
    second=None,
    child=8,
    pregnant=None,
    nominated=None,
    swap=False,
    region="NORTH_WEST",
    whose="ana",
):
    """Ana and Bea with one child. Ana was pregnant unless `whose` says otherwise."""
    trader = {
        "age": 30,
        "self_employment_income": 4_000,
        "hours_worked": 1_900,
        "employment_status": "FT_SELF_EMPLOYED",
    }
    facts = {"ana": {**trader, **(first or {})}, "bea": {**trader, **(second or {})}}
    people = {
        name: {key: every(value, years) for key, value in facts[name].items()}
        for name in (("bea", "ana") if swap else ("ana", "bea"))
    }
    if pregnant:
        people[whose][CONF] = pregnant
    if nominated:
        for name in ("ana", "bea"):
            people[name][CARER] = every(name == nominated, years)
    if child is not None:
        people["child"] = {"age": every(child, years)}
    members = list(people)
    return {
        "people": people,
        "benunits": {"f": {"members": members, "would_claim_uc": every(True, years)}},
        "households": {
            "h": {
                "members": members,
                "region": every(region, years),
                "rent": every(0, years),
                "council_tax": every(0, years),
            }
        },
    }


def build_jobs():
    jobs = {}

    def add(key, situation, ask, years=YEARS, reform=None):
        assert key not in jobs, key
        jobs[key] = dict(situation=situation, ask=ask, years=years, reform=reform)

    # (a) Overlapping entries, each family alone, forwards and backwards.
    for name in VALUES:
        for pattern, (given, truth, _) in PATTERNS.items():
            nonzero = sum(symbol in "ab" for symbol in truth)
            if name == HOME and nonzero > 2:
                continue  # one purchase doesn't take three years
            for backwards in (False, True) if len(given) > 1 else (False,):
                tag = f"a/{name}/{pattern}/{'back' if backwards else 'fwd'}"
                one = family("p", name, entries(pattern, name, backwards))
                add(tag, joined([one]), [name, RESULT[name], "household_net_income"])
    # Couples with a child, the partner nominated or nobody named.
    for pattern in PATTERNS:
        for nominated in ("bea", None):
            tag = f"a/couple/{pattern}/{nominated}"
            add(
                tag,
                couple(
                    years=YEARS,
                    second={
                        "self_employment_income": 0,
                        "employment_income": 10_000,
                        "hours_worked": 1_000,
                        "employment_status": "PT_EMPLOYED",
                    },
                    pregnant=entries(pattern, CONF, False),
                    nominated=nominated,
                ),
                [CONF, CARER, "universal_credit", "household_net_income"],
            )

    # (b) Reforms.
    for name in VALUES:
        for reform in (
            "constant",
            "from-2025",
            "as-last-year",
            "neutralised",
            "neutralised-after",
        ):
            for pattern in ("nothing", "one-year", "second-half-own", "month"):
                if reform.startswith("neutralised") and pattern == "month":
                    pattern = "month-after-year"
                add(
                    f"b/{name}/{reform}/{pattern}",
                    joined([family("p", name, entries(pattern, name, False))]),
                    [name, RESULT[name], "household_net_income"],
                    reform=[reform, name],
                )
    for name in (WD, HOME):
        for pattern in ("nothing", "one-year"):
            case = joined([family("p", name, entries(pattern, name, False))])
            case["people"]["p"]["lifetime_isa_payments"] = every(3_000)
            add(
                f"b/{name}/adds/{pattern}",
                case,
                [name, CHARGE, "household_net_income"],
                reform=["adds", name],
            )
    for reform in (None, "constant-false", "neutralised", "neutralised-after"):
        for nominated in (None, "ana", "bea"):
            for tie in ("traders", "employee"):
                second = (
                    {}
                    if tie == "traders"
                    else {
                        "self_employment_income": 0,
                        "employment_income": 10_000,
                        "hours_worked": 1_000,
                        "employment_status": "PT_EMPLOYED",
                    }
                )
                add(
                    f"b/couple/{reform}/{nominated}/{tie}",
                    couple(second=second, pregnant={"2024": True}, nominated=nominated),
                    [CONF, CARER, "universal_credit", "household_net_income"],
                    years=[2024, 2025, 2026],
                    reform=[reform, CONF] if reform else None,
                )

    # (d) A first home, the year it is bought and the year after.
    def saver(first_year, second_year, year=2025, region="NORTH_WEST"):
        """`first_year` and `second_year`: facts entered for each of two years."""
        home_facts = {
            "price": "main_residential_property_purchased",
            "uk": "main_residential_property_purchased_is_in_uk",
            "mortgage": "main_residential_property_purchased_with_mortgage",
        }
        names = {
            "gross": WD,
            "home": HOME,
            "months": "lifetime_isa_months_since_first_payment",
            "buyer": "lifetime_isa_first_time_buyer",
            "ill": "lifetime_isa_terminally_ill",
            "age": "age",
            "pay": "employment_income",
        }
        person, home = {}, {"region": {str(year): region}, "rent": {str(year): 0}}
        home["council_tax"] = {str(year): 0}
        for when, facts in ((year, first_year), (year + 1, second_year)):
            for key, value in facts.items():
                table = home if key in home_facts else person
                table.setdefault(home_facts.get(key) or names[key], {})[str(when)] = (
                    value
                )
        return joined([("p", person, {}, home)])

    purchase = dict(
        gross=30_000,
        home=30_000,
        price=300_000,
        uk=True,
        mortgage=True,
        buyer=True,
        months=30,
        ill=False,
        age=34,
        pay=28_000,
    )
    changes = {
        "plain": {},
        "price-449999": dict(price=449_999),
        "price-450000": dict(price=450_000),
        "price-450001": dict(price=450_001),
        "price-450000.5": dict(price=450_000.5),
        "price-600000": dict(price=600_000),
        "months-0": dict(months=0),
        "months-11": dict(months=11),
        "months-12": dict(months=12),
        "months-13": dict(months=13),
        "age-59": dict(age=59, home=0, price=0),
        "age-60": dict(age=60, home=0, price=0),
        "age-61": dict(age=61, home=0, price=0),
        "ill": dict(ill=True, home=0, price=0),
        "ill-above-cap": dict(ill=True, price=700_000),
        "age-60-above-cap": dict(age=60, price=700_000),
        "owned-before": dict(buyer=False),
        "abroad": dict(uk=False),
        "cash-purchase": dict(mortgage=False),
        "part-for-fees": dict(home=26_000),
        "no-home": dict(home=0, price=0),
        "above-cap-11-months": dict(price=451_000, months=11),
    }
    after = {
        "blank": {},
        "none-entered": dict(gross=0, home=0),
        "other-withdrawal": dict(gross=6_000),
        "other-withdrawal-no-home": dict(gross=6_000, home=0, price=0),
        "balance-on-completion": dict(gross=9_000, home=9_000, price=300_000),
    }
    for label, change in changes.items():
        for label_after, second in after.items():
            if label_after == "balance-on-completion" and label != "plain":
                continue
            first = {**purchase, **change}
            age = {"age": first["age"] + 1}
            for year in (2025, 2026) if label_after == "blank" else (2025,):
                add(
                    f"d/{label}/{label_after}/{year}",
                    saver(first, {**age, **second}, year),
                    [CHARGE, "household_net_income"],
                    years=[year, year + 1],
                )
    # Above the cap in 2027-28, when the reduced charge applies all year.
    for price in (450_000, 450_001):
        first = {**purchase, "price": price}
        add(
            f"d/price-{price}/blank/2027",
            saver(first, {"age": 35}, 2027),
            [CHARGE, "household_net_income"],
            years=[2027, 2028],
        )
    # Withdrawals before the purchase, and from 59 to 60.
    before = {**purchase, "gross": 5_000, "home": 0, "price": 0, "months": 6}
    add(
        "d/charged-then-home/2025",
        saver(before, {**purchase, "age": 35, "months": 18}),
        [CHARGE, "household_net_income"],
        years=[2025, 2026],
    )
    for ill in (True, False):
        add(
            f"d/ill-in-second-year-{ill}/2025",
            saver(
                {**purchase, "home": 0, "price": 0},
                {"age": 35, "gross": 4_000, "home": 0, "price": 0, "ill": ill},
            ),
            [CHARGE, "household_net_income"],
            years=[2025, 2026],
        )
    # The 20% charge.
    plain = {**purchase, "gross": 10_000, "home": 0, "price": 0}
    for year in (2018, 2019, 2020, 2021):
        for label, first, second in (
            ("blank", plain, {"age": 35}),
            ("again", plain, {"age": 35, "gross": 10_000}),
            ("home", {**plain, "home": 10_000, "price": 200_000}, {"age": 35}),
            (
                "home-above-cap",
                {**plain, "home": 10_000, "price": 500_000},
                {"age": 35},
            ),
            ("age-60", {**plain, "age": 60}, {"age": 61}),
            ("ill", {**plain, "ill": True}, {"age": 35}),
        ):
            add(
                f"d/charge-{label}/{year}",
                saver(first, second, year),
                [CHARGE, "household_net_income"],
                years=[year, year + 1],
            )

    # (e) Who the carer is where facts tie.
    differences = {
        "all-tie": ({}, {}),
        "hours-tie-then-age": ({"age": 31}, {}),
        "hours-tie-then-age-b": ({}, {"age": 31}),
        "hours-differ": ({"hours_worked": 1_000}, {}),
        "hours-differ-b": ({}, {"hours_worked": 1_000}),
        "age-ties-then-trade": (
            {},
            {
                "self_employment_income": 0,
                "employment_income": 6_000,
                "employment_status": "FT_EMPLOYED",
            },
        ),
        "profit-differs": ({"self_employment_income": 5_000}, {}),
        "profit-differs-b": ({}, {"self_employment_income": 5_000}),
        "profit-against-loss": (
            {"self_employment_income": 3_000},
            {"self_employment_income": -3_000},
        ),
        "pay-differs": ({"employment_income": 3_000}, {"employment_income": 1_000}),
        "pay-differs-b": ({"employment_income": 1_000}, {"employment_income": 3_000}),
        "pay-ties": ({"employment_income": 2_000}, {"employment_income": 2_000}),
    }
    for label, (first, second) in differences.items():
        for child in (0, 1, 2, 3, 8, 12, 13, None):
            if child in (0, 1, 2, 3, 12, 13, None) and label not in (
                "all-tie",
                "pay-ties",
                "profit-differs",
                "age-ties-then-trade",
            ):
                continue
            for whose in ("ana", "bea", "neither"):
                for swap in (False, True) if child in (2, 8) else (False,):
                    for nominated in (None, "ana", "bea") if not swap else (None,):
                        if child is None and nominated:
                            continue
                        add(
                            f"e/{label}/{child}/{whose}/{swap}/{nominated}",
                            couple(
                                years=(2025, 2026),
                                first=first,
                                second=second,
                                child=child,
                                pregnant=None if whose == "neither" else {"2025": True},
                                whose="ana" if whose == "neither" else whose,
                                nominated=nominated,
                                swap=swap,
                            ),
                            [CONF, CARER, "universal_credit", "household_net_income"],
                            years=[2025, 2026],
                        )
    return jobs


JOBS = build_jobs()


def reform_for(kind, name):
    from policyengine_core.model_api import Reform

    from policyengine_uk.system import system

    base = type(system.variables[name])
    value = VALUES[name]["b" if name != CONF else "a"]
    if name == PREG:
        value = 26

    def body(self_formula):
        fields = {"value_type": base.value_type, "entity": base.entity}
        fields |= {"label": base.label, "definition_period": base.definition_period}
        if hasattr(base, "default_value"):
            fields["default_value"] = base.default_value
        return type(
            name,
            (__import__("policyengine_core").variables.Variable,),
            {**fields, **self_formula},
        )

    def constant(entity, period, parameters):
        return entity.filled_array(value)

    def never(entity, period, parameters):
        return entity.filled_array(False)

    def as_last_year(entity, period, parameters):
        if period.start.year <= 2023:
            return entity.filled_array(VALUES[name]["z"])
        return entity(name, period.last_year)

    class change(Reform):
        def apply(self):
            if kind == "constant":
                self.update_variable(body({"formula": constant}))
            elif kind == "constant-false":
                self.update_variable(body({"formula": never}))
            elif kind == "from-2025":
                self.update_variable(body({"formula_2025": constant}))
            elif kind == "as-last-year":
                self.update_variable(body({"formula": as_last_year}))
            elif kind == "adds":
                self.update_variable(body({"adds": ["lifetime_isa_payments"]}))
            elif kind == "neutralised":
                self.neutralize_variable(name)

    return change


def shown(values):
    found = []
    for value in values:
        value = getattr(value, "name", value)
        found.append(value if isinstance(value, str) else round(float(value), 2))
    return found


def answers(sim, ask, years, backwards=False):
    found = {}
    for year in years[::-1] if backwards else years:
        for name in ask:
            found[f"{name}@{year}"] = shown(sim.calculate(name, year))
    return found


def run(job, backwards=False):
    from policyengine_uk import Simulation

    try:
        reform = job["reform"]
        if reform and reform[0] == "neutralised-after":
            sim = Simulation(situation=job["situation"])
            sim.tax_benefit_system.neutralize_variable(reform[1])
        else:
            made = reform_for(*reform) if reform else None
            sim = Simulation(situation=job["situation"], reform=made)
        return answers(sim, job["ask"], job["years"], backwards)
    except Exception as error:
        return {"error": f"{type(error).__name__}: {error}"[:300]}


def save(label, found):
    os.makedirs("/tmp/open3291", exist_ok=True)
    label = "".join(c if c.isalnum() else "_" for c in label)
    with open(f"/tmp/open3291/{label}.json", "w") as file:
        json.dump(found, file)


if pytest:
    pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
    SIZE = 10
    BATCHES = [
        (group, start)
        for group in "abde"
        for start in range(0, sum(key[0] == group for key in JOBS), SIZE)
    ]

    @pytest.mark.parametrize(
        "group, start", BATCHES, ids=[f"{g}x{s}" for g, s in BATCHES]
    )
    def test_alone(group, start):
        keys = sorted(key for key in JOBS if key[0] == group)[start : start + SIZE]
        save(f"{group}{start}", {key: run(JOBS[key]) for key in keys})

    @pytest.mark.parametrize("backwards", [False, True])
    @pytest.mark.parametrize("name", list(VALUES))
    def test_together(name, backwards):
        """Every pattern in one simulation, so the entries of one family stand
        beside other families' entries for other periods."""
        ask = [name, RESULT[name]]
        good = []
        for pattern, (_, truth, _) in PATTERNS.items():
            if name == HOME and sum(symbol in "ab" for symbol in truth) > 2:
                continue
            one = family(pattern, name, entries(pattern, name, backwards))
            probe = dict(situation=joined([one]), ask=[name], years=[2024], reform=None)
            if "error" not in run(probe):
                good.append(one)
        good = good[::-1] if backwards else good
        job = dict(situation=joined(good), ask=ask, years=YEARS, reform=None)
        key = f"together/{name}/{'back' if backwards else 'fwd'}"
        found = run(job, backwards)
        save(key, {key: {"order": [one[0] for one in good], **found}})
