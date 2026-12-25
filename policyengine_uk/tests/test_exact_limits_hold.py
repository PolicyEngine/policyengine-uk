"""Which side of a limit a household exactly on it falls.

Each limit is tested with amounts a penny (or a tenth of an hour) below it,
exactly on it and the same step above it, with the amount in one input and split
over two or three. Two monthly Universal Credit limits take a step of 36p a year. The model stores amounts in 32 bits, so a sum that is
exact in pounds and pence can come out a fraction of a penny off.

The sides were checked against the texts on the uk-law-texts branch, except for
17 of the limits. The 15 Council Tax Reduction limits and the two for the
Childcare Offer for Wales follow the wording in the model's own files.

Amounts 1% either side of the limit are tested too, with no exceptions.

``KNOWN_FAILURES`` names the limits that go wrong (issue #3292), and whether it
is just below the limit, exactly on it or just above it, with the amount split
or in one input ("undivided"). The test fails when
anything else goes wrong, and when something named no longer does, so the list
only shrinks unless someone adds to it. Don't.
"""

from dataclasses import dataclass, field

import numpy as np
import pytest

from policyengine_uk import Simulation

KNOWN_FAILURES = {
    "adjusted net income, Tax-Free Childcare": {"exact", "above"},
    "adjusted net income, 30 hours": {"exact", "above"},
    "gross income, Childcare Offer for Wales": {"exact", "above"},
    "minimum income, Tax-Free Childcare": {"exact"},
    "minimum income, Tax-Free Childcare, 2019": {"exact", "exact, undivided"},
    "minimum income, 30 hours": {"exact"},
    "minimum earnings, Childcare Offer for Wales": {"exact"},
    "benefit cap earnings exemption": {"exact"},
    "Working Tax Credit, 24 joint hours": {"exact"},
    "Working Tax Credit, 30 joint hours": {"exact"},
    "Parents' Learning Allowance income": {"exact", "exact, undivided"},
    "Adult Dependants' Grant income": {"exact", "exact, undivided"},
    "pension annual allowance threshold income": {"exact", "above"},
    "savings allowance, basic rate limit": {"exact"},
    "savings allowance, higher rate limit": {"exact", "above"},
    "Winter Fuel Payment charge": {"exact"},
    "Child Benefit charge, first step": {"exact"},
}

INCOMES = ("employment_income", "private_pension_income", "savings_interest_income")
PARTNER_INCOMES = tuple(f"partner:{name}" for name in INCOMES)
NON_SAVINGS = ("employment_income", "private_pension_income", "property_income")
CAPITAL = ("savings", "cash_isa", "stocks_and_shares_isa")
STUDENT = {
    "current_education": "TERTIARY",
    "is_parent": True,
    "maintenance_loan_in_higher_education": True,
}
NO_UC = {"would_claim_uc": False, "would_claim_pc": False}
TAX_CREDITS = {"working_tax_credit_reported": 3_000}
CARER = {
    "care_hours": 40,
    "cares_for_severely_disabled_person": True,
    "is_carer_for_benefits": True,
}


@dataclass
class Limit:
    name: str
    year: int
    # The limit in pence, or in tenths of an hour.
    limit: int
    variable: str
    # Whether the outcome holds just below the limit, on it and just above it.
    sides: tuple
    # Inputs the amount goes in. "partner:" puts one on the second adult,
    # "household:" on the household. The first holds the undivided amount.
    inputs: tuple
    # Splits known to go wrong, tested as well as the fixed ones. Each adds up to
    # the limit, or to a step either side of it.
    known: tuple = ()
    outcome: callable = field(default=lambda value: value > 0)
    person: dict = field(default_factory=dict)
    benunit: dict = field(default_factory=dict)
    household: dict = field(default_factory=dict)
    child: bool = False
    scale: int = 100
    single: bool = True
    # How far either side of the limit is tested.
    step: int = 1
    # The first input's smallest share of the amount, in per cent.
    first_share: int = 53

    def splits(self, total):
        """The undivided amount, fixed splits, and the known ones."""
        found = [(total,)] if self.single else []
        count = len(self.inputs)
        for step in range(12) if count > 1 else ():
            first = total * (self.first_share + step * 2) // 100
            rest = total - first
            second = rest * ((step + 1) * 53 % 97) // 97
            found.append(
                (first, rest) if count == 2 else (first, second, rest - second)
            )
        return found + [split for split in self.known if sum(split) == total]


LIMITS = [
    # Capital of more than £16,000 rules out an award; £16,000 does not.
    *(
        Limit(
            f"{name} capital, {year}",
            year,
            limit,
            variable,
            (True, True, False),
            tuple(f"household:{source}" for source in sources),
            **inputs,
        )
        for name, year, limit, variable, sources, inputs in [
            ("Universal Credit", 2016, 16_000_00, "is_uc_eligible", CAPITAL, {}),
            ("Universal Credit", 2026, 16_000_00, "is_uc_eligible", CAPITAL, {}),
            *(
                (
                    "Housing Benefit",
                    year,
                    16_000_00,
                    "housing_benefit_eligible",
                    CAPITAL,
                    {
                        "person": {"age": 80},
                        "benunit": NO_UC,
                        "household": {
                            "rent": 8_000,
                            "tenure_type": "RENT_FROM_COUNCIL",
                        },
                    },
                )
                for year in (2016, 2026)
            ),
            *(
                (
                    "Income Support",
                    year,
                    16_000_00,
                    "income_support_eligible",
                    CAPITAL,
                    {
                        "person": {"income_support_reported": 3_000, **CARER},
                        "benunit": NO_UC,
                    },
                )
                for year in (2016, 2025)
            ),
            *(
                (
                    benefit,
                    2016,
                    16_000_00,
                    f"{prefix}_eligible",
                    CAPITAL,
                    {"person": {f"{prefix}_reported": 3_000}, "benunit": NO_UC},
                )
                for benefit, prefix in (
                    ("Jobseeker's Allowance", "jsa_income"),
                    ("Employment and Support Allowance", "esa_income"),
                )
            ),
            *(
                (
                    f"Council Tax Reduction, {region}, aged {age}",
                    year,
                    16_000_00,
                    "council_tax_reduction",
                    ("savings",),
                    {
                        "person": {"age": age},
                        "benunit": NO_UC,
                        "household": {"region": region, "council_tax": 1_500},
                    },
                )
                for year in (2016, 2026)
                for region, age in (
                    ("LONDON", 80),
                    ("WALES", 80),
                    ("SCOTLAND", 80),
                    ("WALES", 40),
                    ("SCOTLAND", 40),
                )
            ),
            *(
                (
                    f"Council Tax Reduction, {council}",
                    2026,
                    limit,
                    "council_tax_reduction",
                    ("savings",),
                    {
                        "benunit": NO_UC,
                        "household": {
                            "region": region,
                            "local_authority": council,
                            "council_tax": 1_500,
                        },
                    },
                )
                for council, region, limit in (
                    ("NEWHAM", "LONDON", 6_000_00),
                    ("MERTON", "LONDON", 16_000_00),
                    ("WESTMINSTER", "LONDON", 16_000_00),
                    ("KINGSTON_UPON_THAMES", "LONDON", 16_000_00),
                    ("OXFORD", "SOUTH_EAST", 16_000_00),
                )
            ),
        ]
    ),
    # £12,570: Class 2 is due on profits above the lower profits threshold.
    # £5,965: before 2022-23, on profits of the small profits threshold or more.
    Limit(
        "Class 2 lower profits threshold",
        2023,
        12_570_00,
        "ni_class_2",
        (False, False, True),
        ("self_employment_income",),
    ),
    Limit(
        "Class 2 small profits threshold",
        2016,
        5_965_00,
        "ni_class_2",
        (False, True, True),
        ("self_employment_income",),
    ),
    # £196 a week. A fraction of a penny a week is disregarded, so the first
    # excluded amount is £196.01 a week.
    Limit(
        "Carer Support Payment earnings",
        2025,
        196_01 * 52,
        "carer_support_payment_pre_couple_limit",
        (True, False, False),
        ("employment_income", "self_employment_income"),
        person={**CARER, "would_claim_carers_allowance": True},
        household={"region": "SCOTLAND"},
    ),
    Limit(
        "Carer's Allowance earnings",
        2025,
        196_01 * 52,
        "carers_allowance_weekly_earnings_above_limit",
        (False, True, True),
        ("employment_income",),
    ),
    # Income equal to the whole award leaves nothing to pay. Awards are monthly, in
    # whole pence (UC Regs 2013 regs. 6 and 17), so income a penny a year less
    # rounds to the same month. 36p less is 3p a month, which is payable.
    Limit(
        "Universal Credit tapered to nothing",
        2026,
        5_098_80,
        "universal_credit",
        (True, False, False),
        ("private_pension_income", "maternity_allowance"),
        step=36,
    ),
    # The limits below go wrong on main.
    *(
        Limit(
            name,
            2026,
            100_000_00,
            variable,
            (True, True, False),
            INCOMES,
            (
                (75_516_70, 19_529_60, 4_953_70),
                (73_850_38, 12_428_81, 13_720_81),
                (82_323_20, 14_983_60, 2_693_20),
                (87_242_98, 8_048_23, 4_708_80),
                (69_482_87, 5_306_69, 25_210_45),
                (81_968_41, 7_232_08, 10_799_52),
            ),
            household={"region": region},
            child=region == "LONDON",
        )
        for name, variable, region in (
            (
                "adjusted net income, Tax-Free Childcare",
                "tax_free_childcare_meets_income_requirements",
                "LONDON",
            ),
            (
                "adjusted net income, 30 hours",
                "extended_childcare_entitlement_meets_income_requirements",
                "LONDON",
            ),
            (
                "gross income, Childcare Offer for Wales",
                "wales_childcare_offer_parent_condition",
                "WALES",
            ),
        )
    ),
    # 16 hours a week at £10.42 for 52 weeks.
    *(
        Limit(
            name,
            2023,
            10_42 * 16 * 52,
            variable,
            (False, True, True),
            ("employment_income", "self_employment_income"),
            known,
            household={"region": region},
        )
        for name, variable, region, known in (
            (
                "minimum income, Tax-Free Childcare",
                "tax_free_childcare_meets_income_requirements",
                "LONDON",
                ((781_43, 7_888_01), (5_594_36, 3_075_08)),
            ),
            (
                "minimum income, 30 hours",
                "extended_childcare_entitlement_meets_income_requirements",
                "LONDON",
                ((5_347_32, 3_322_12), (4_878_01, 3_791_43)),
            ),
            (
                "minimum earnings, Childcare Offer for Wales",
                "wales_childcare_offer_parent_condition",
                "WALES",
                ((4_847_57, 3_821_87), (6_168_53, 2_500_91)),
            ),
        )
    ),
    # 16 hours a week at £8.21 for 52 weeks. One job is refused too.
    Limit(
        "minimum income, Tax-Free Childcare, 2019",
        2019,
        8_21 * 16 * 52,
        "tax_free_childcare_meets_income_requirements",
        (False, True, True),
        ("employment_income", "self_employment_income"),
    ),
    # 16 hours at £12.71 x 52 / 12, rounded down to £881 a month.
    Limit(
        "benefit cap earnings exemption",
        2026,
        881_00 * 12,
        "is_uc_benefit_cap_exempt_earnings",
        (False, True, True),
        (
            "employment_income",
            "partner:employment_income",
            "partner:statutory_sick_pay",
        ),
        ((8_700_10, 1_329_00, 542_90), (6_101_46, 215_28, 4_255_26)),
    ),
    Limit(
        "Working Tax Credit, 24 joint hours",
        2024,
        24_0,
        "is_WTC_eligible",
        (False, True, True),
        ("weekly_hours", "partner:weekly_hours"),
        ((16_3, 7_7), (20_8, 3_2)),
        person=TAX_CREDITS,
        benunit=NO_UC,
        child=True,
        scale=10,
        single=False,
        # One of the couple must work at least 16 hours.
        first_share=70,
    ),
    Limit(
        "Working Tax Credit, 30 joint hours",
        2024,
        30_0,
        "WTC_worker_element",
        (False, True, True),
        ("weekly_hours", "partner:weekly_hours"),
        ((16_3, 13_7), (23_3, 6_7)),
        person=TAX_CREDITS,
        benunit=NO_UC,
        child=True,
        scale=10,
        # Thirty hours by one of them qualifies without the other's.
        single=False,
        first_share=54,
    ),
    # Nothing where the income "exceeds" £18,957.98 or £15,835.98 (SI 2011/1986
    # reg. 47(3B) and (1B)). It is the partner's income, not the student's.
    Limit(
        "Parents' Learning Allowance income",
        2026,
        18_957_98,
        "parents_learning_allowance",
        (True, True, False),
        PARTNER_INCOMES,
        person=STUDENT,
        child=True,
    ),
    Limit(
        "Adult Dependants' Grant income",
        2026,
        15_835_98,
        "adult_dependants_grant_eligible",
        (True, True, False),
        PARTNER_INCOMES,
        person=STUDENT,
    ),
    Limit(
        "pension annual allowance threshold income",
        2026,
        200_000_00,
        "pension_annual_allowance",
        (True, True, False),
        NON_SAVINGS,
        (
            (26_808_40, 168_572_70, 4_618_90),
            (114_187_99, 73_844_75, 11_967_26),
            (144_131_84, 12_776_32, 43_091_85),
            (158_044_07, 10_499_89, 31_456_05),
        ),
        person={"employer_pension_contributions": 70_000},
        outcome=lambda value: value >= 60_000,
    ),
    Limit(
        "savings allowance, basic rate limit",
        2026,
        50_270_00,
        "savings_allowance",
        (True, True, False),
        NON_SAVINGS,
        ((23_090_80, 20_749_40, 6_429_80), (30_535_96, 12_674_92, 7_059_12)),
        outcome=lambda value: value >= 1_000,
    ),
    Limit(
        "savings allowance, higher rate limit",
        2026,
        125_140_00,
        "savings_allowance",
        (True, True, False),
        NON_SAVINGS,
        (
            (14_633_70, 108_095_70, 2_410_60),
            (97_525_45, 23_785_81, 3_828_74),
            (109_633_12, 9_352_84, 6_154_05),
            (88_917_41, 28_319_55, 7_903_05),
        ),
        outcome=lambda value: value >= 500,
    ),
    Limit(
        "Winter Fuel Payment charge",
        2025,
        35_000_00,
        "winter_fuel_payment_charge",
        (False, False, True),
        ("private_pension_income", "state_pension_reported", "savings_interest_income"),
        ((4_399_70, 28_803_00, 1_797_30), (21_750_98, 11_028_04, 2_220_98)),
        person={"age": 75},
        benunit=NO_UC,
    ),
    Limit(
        "Child Benefit charge, first step",
        2026,
        60_200_00,
        "CB_HITC",
        (False, True, True),
        INCOMES,
        ((16_668_90, 39_011_90, 4_519_20), (45_511_74, 11_322_92, 3_365_34)),
        child=True,
    ),
    # £4,582 less £1 for every complete £4.16 over £25,000, and nothing under
    # £50 (SI 2011/1986 reg. 80C). 4,533 steps are £18,857.28 and leave £49.
    Limit(
        "maintenance loan at 60 or over",
        2026,
        43_857_28,
        "maintenance_loan",
        (True, False, False),
        INCOMES,
        person={"age": 65, "maintenance_loan_in_higher_education": True},
    ),
    # £203.50 a week.
    Limit(
        "ESA permitted work earnings",
        2026,
        203_50 * 52,
        "esa_income_claimant_remunerative_work",
        (False, False, True),
        ("employment_income", "self_employment_income"),
        ((2_328_10, 8_253_90), (8_366_73, 2_215_27)),
        person={"weekly_hours": 10},
    ),
    # £3,850 over three assessment periods is £15,400 a year. A month counts to the
    # nearest penny, up to £1,283.34 (SI 2014/2147 reg. 1(4), UC Regs 2013 reg. 6),
    # so £15,400.12 a year still passes. 36p over is £1,283.36, which doesn't.
    Limit(
        "earned income, two-year-olds' places",
        2026,
        15_400_00,
        "meets_universal_credit_criteria_for_targeted_childcare_entitlement",
        (True, True, False),
        # Nobody here earns enough to pay tax or National Insurance.
        (
            "employment_income",
            "partner:employment_income",
            "partner:statutory_sick_pay",
        ),
        ((10_393_23, 4_438_99, 567_78),),
        household={"rent": 12_000, "tenure_type": "RENT_PRIVATELY"},
        child=True,
        single=False,
        step=36,
    ),
]


def wrong_sides(limits, year):
    """The names of ``limits`` with a household on the wrong side, and for each
    such household where it is, its amounts
    and the model's result. All households are separate ones in one simulation."""
    people, benunits, households, cases = {}, {}, {}, []

    def dated(inputs):
        return {key: {year: value} for key, value in inputs.items()}

    for limit in limits:
        # 1% either side is clear of any rounding, so it has no excuse.
        clear = max(1, limit.limit // 100)
        points = (
            ("below", -limit.step, limit.sides[0]),
            ("exact", 0, limit.sides[1]),
            ("above", limit.step, limit.sides[2]),
            ("clearly below", -clear, limit.sides[0]),
            ("clearly above", clear, limit.sides[2]),
        )
        for side, offset, expected in points:
            for split in limit.splits(limit.limit + offset):
                number = len(cases)
                adults = [{"age": 40, **limit.person}]
                home = {"region": "LONDON", **limit.household}
                if any(name.startswith("partner:") for name in limit.inputs):
                    adults.append({"age": 40})
                for name, part in zip(limit.inputs, split):
                    place, _, variable = name.rpartition(":")
                    target = {"": adults[0], "partner": adults[-1], "household": home}
                    target[place][variable] = part / limit.scale
                members = []
                for inputs in adults + [{"age": 3}] * limit.child:
                    members.append(f"person_{len(people)}")
                    people[members[-1]] = dated(inputs)
                benunits[f"b{number}"] = {"members": members, **dated(limit.benunit)}
                households[f"h{number}"] = {"members": members, **dated(home)}
                cases.append((limit, side, split, expected, members[0]))
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    row = {name: index for index, name in enumerate(people)}
    found = {}
    for number, (limit, side, split, expected, first) in enumerate(cases):
        variable = simulation.tax_benefit_system.variables[limit.variable]
        index = row[first] if variable.entity.is_person else number
        value = simulation.calculate(limit.variable, year)[index]
        if bool(limit.outcome(value)) != expected:
            found.setdefault(limit.name, []).append(
                (side + ", undivided" * (len(split) == 1), split, float(value))
            )
    return found


@pytest.mark.parametrize("year", sorted({limit.year for limit in LIMITS}))
def test_each_limit_holds_except_the_known_failures(year):
    limits = [limit for limit in LIMITS if limit.year == year]
    wrong = wrong_sides(limits, year)
    known = {
        (limit.name, side)
        for limit in limits
        for side in KNOWN_FAILURES.get(limit.name, ())
    }
    found = {(name, case[0]) for name, cases in wrong.items() for case in cases}
    new = {(name, side): wrong[name] for name, side in found - known}
    assert not new, f"These limits go wrong: {new}"
    fixed = sorted(known - found)
    assert not fixed, f"Now right, so remove from KNOWN_FAILURES: {fixed}"


def test_every_known_failure_is_a_limit_and_names_are_unique():
    names = [limit.name for limit in LIMITS]
    assert np.unique(names).size == len(names)
    assert set(KNOWN_FAILURES) <= set(names)


@pytest.mark.parametrize("limit", LIMITS, ids=lambda limit: limit.name)
def test_known_splits_add_up_to_the_limit_or_a_step_from_it(limit):
    sums = {limit.limit - limit.step, limit.limit, limit.limit + limit.step}
    assert {sum(split) for split in limit.known} <= sums


def test_carers_allowance_mixed_splits_of_the_pay_limit():
    # Keep the original 12 splits at each of the five points. The same
    # annual total buys fewer weekly pence when part of it is profit.
    limit = 196_01 * 52
    people, expected = {}, []
    clear = limit // 100
    for offset in (-clear, -1, 0, 1, clear):
        total = limit + offset
        for share in range(53, 76, 2):
            pay = total * share // 100
            profit = total - pay
            # In pence, floor pay / 52 + profit * 7 / 365 only once.
            weekly = (pay * 365 + profit * 7 * 52) // (52 * 365)
            expected.append(max(0, weekly - 196_00))
            people[f"p{len(people)}"] = {
                "age": {2025: 40},
                "employment_income": {2025: pay / 100},
                "self_employment_income": {2025: profit / 100},
            }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {f"b{k}": {"members": [k]} for k in people},
            "households": {
                f"h{k}": {"members": [k], "region": {2025: "LONDON"}} for k in people
            },
        }
    )
    excess = simulation.calculate("carers_allowance_weekly_earnings_above_limit", 2025)
    np.testing.assert_array_equal(np.rint(excess * 100), expected)
