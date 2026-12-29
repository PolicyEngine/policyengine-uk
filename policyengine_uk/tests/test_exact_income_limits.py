"""A person whose amounts add up to exactly a limit falls on the law's side.

The model stores amounts as 32-bit numbers. Pay of £75,516.70, a pension of
£19,529.60 and interest of £4,953.70 are exactly £100,000, but their 32-bit sum
is £100,000.0078. Every expected value here follows from the pounds and pence.
"""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

THREE_INCOMES = (
    "employment_income",
    "private_pension_income",
    "savings_interest_income",
)


def simulate(year, families, reform=None):
    """One simulation of separate households. A family is a pair: its members'
    inputs, and its household's inputs."""
    people, benunits, households = {}, {}, {}
    for number, (members, household) in enumerate(families):
        names = [f"person_{number}_{place}" for place in range(len(members))]
        for name, member in zip(names, members):
            inputs = {"age": 40, **member}
            people[name] = {key: {year: value} for key, value in inputs.items()}
        benunits[f"benunit_{number}"] = {"members": names}
        households[f"household_{number}"] = {
            "members": names,
            "region": {year: household.get("region", "LONDON")},
            **{k: {year: v} for k, v in household.items() if k != "region"},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


def of_first_members(simulation, variable, year, families):
    values = np.asarray(simulation.calculate(variable, year))
    starts = np.cumsum([0] + [len(members) for members, _ in families[:-1]])
    return values[starts]


def splits(pence, count=60):
    """Split an amount in pence over three inputs, in ``count`` fixed ways."""
    found = []
    for step in range(1, count + 1):
        first = pence * (step * 37 % 101) // 101
        second = (pence - first) * (step * 53 % 97) // 97
        found.append((first, second, pence - first - second))
    return found


def three_incomes(pence):
    return [
        dict(zip(THREE_INCOMES, (part / 100 for part in split)))
        for split in splits(pence)
    ]


EXPECTED = "tax_free_childcare_expected_declaration_period_income"
CHILD = {"age": 3}


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
@pytest.mark.parametrize("year", [2018, 2026])
def test_income_of_exactly_100_000_does_not_exceed_the_childcare_limit(year, region):
    # "does not exceed £100,000": £99,999.99 and £100,000 pass, £100,000.01 fails.
    known = {
        "employment_income": 75_516.70,
        "private_pension_income": 19_529.60,
        "savings_interest_income": 4_953.70,
    }
    families, expected = [([known, CHILD], {"region": region})], [True]
    for pence, within in ((9_999_999, True), (10_000_000, True), (10_000_001, False)):
        for incomes in three_incomes(pence):
            families.append(([incomes, CHILD], {"region": region}))
            # Pay below the minimum wage for 16 hours fails the other test:
            # £7.83 (2018) or £12.71 (2026) x 16 x 52.
            minimum = {2018: 6_514.56, 2026: 10_574.72}[year]
            expected.append(within and incomes["employment_income"] >= minimum)
    simulation = simulate(year, families)
    for variable in (
        "tax_free_childcare_meets_income_requirements",
        "extended_childcare_entitlement_meets_income_requirements",
    ):
        result = of_first_members(simulation, variable, year, families)
        np.testing.assert_array_equal(result, expected, err_msg=variable)


def test_gift_aid_brings_income_down_to_exactly_100_000():
    # A gift of £x is £1.25x gross, so income of £100,000 plus that is exactly
    # £100,000 of adjusted net income. Income stays below £131,072, above which
    # a 32-bit number can't hold each penny.
    families, expected = [], []
    for gift_pence in (100_004, 1_000_040, 2_479_996):
        for pence, within in ((-1, True), (0, True), (1, False)):
            for incomes in three_incomes(10_000_000 + gift_pence * 5 // 4 + pence):
                member = {**incomes, "gift_aid": gift_pence / 100}
                families.append(([member, CHILD], {}))
                expected.append(within and incomes["employment_income"] >= 10_574.72)
    simulation = simulate(2026, families)
    result = of_first_members(
        simulation, "tax_free_childcare_meets_income_requirements", 2026, families
    )
    np.testing.assert_array_equal(result, expected)


def test_a_pension_brings_high_pay_down_to_exactly_100_000():
    # £140,371.73 - £40,371.73 and £110,000.55 split over three incomes less
    # £10,000.55 are both £100,000.
    families = (
        [
            (
                [
                    {
                        "employment_income": 140_371.73,
                        "employee_pension_contributions": 40_371.73,
                    },
                    CHILD,
                ],
                {},
            )
        ]
        + [
            (
                [
                    {"employment_income": 140_371.73, "employment_expenses": 40_371.73},
                    CHILD,
                ],
                {},
            ),
            # £50,000 and three of £16,666.6667, stored as £16,666.666016, are not
            # over £100,000.
            (
                [
                    {
                        "employment_income": 50_000,
                        "private_pension_income": 16_666.6667,
                        "savings_interest_income": 16_666.6667,
                        "property_income": 16_666.6667,
                    },
                    CHILD,
                ],
                {},
            ),
        ]
        + [
            ([{**incomes, "employee_pension_contributions": 10_000.55}, CHILD], {})
            for incomes in three_incomes(11_000_055)
            if incomes["employment_income"] >= 30_000
        ]
    )
    simulation = simulate(2026, families)
    result = of_first_members(
        simulation, "tax_free_childcare_meets_income_requirements", 2026, families
    )
    assert result.all()


def test_an_income_built_from_two_inputs_counts_to_the_penny():
    # £73,917.50 + £12,325.48 + £13,757.02 = £100,000.
    # £54,992.09 - £4,990.08 + £10,197.99 = £60,200.
    # £49,514.75 - £5,989.76 + £6,745.01 = £50,270.
    # £50,000.10 + £3,000.30, all paid into a pension, leaves nothing.
    families = [
        ([member, CHILD], {})
        for member in (
            {
                "employment_income": 73_917.50,
                "statutory_maternity_pay": 12_325.48,
                "private_pension_income": 13_757.02,
            },
            {
                "employment_income": 54_992.09,
                "employment_expenses": 4_990.08,
                "private_pension_income": 10_197.99,
            },
            {
                "employment_income": 49_514.75,
                "employment_expenses": 5_989.76,
                "private_pension_income": 6_745.01,
            },
            {
                "employment_income": 50_000.10,
                "self_employment_income": 3_000.30,
                "personal_pension_contributions": 53_000.40,
            },
        )
    ]
    # Many more: pay and maternity pay, pay less expenses, profit less capital
    # allowances, or two kinds of interest, with a pension that makes up £100,000.
    for step in range(1, 61):
        pay = 5_000_000 + 41_237 * step
        other = 300_007 + 12_343 * step
        for first, name, sign in (
            ("employment_income", "statutory_maternity_pay", 1),
            ("employment_income", "employment_expenses", -1),
            ("self_employment_income", "capital_allowances", -1),
            ("savings_interest_income", "other_investment_income", 1),
        ):
            member = {
                first: pay / 100,
                name: other / 100,
                "private_pension_income": (10_000_000 - pay - sign * other) / 100,
            }
            families.append(([member, CHILD], {}))
    simulation = simulate(2026, families)
    income = of_first_members(simulation, "adjusted_net_income", 2026, families)
    np.testing.assert_array_equal(
        income, [100_000, 60_200, 50_270, 0] + [100_000] * 240
    )


def test_a_total_of_several_inputs_counts_to_the_penny():
    # Each line adds up to the limit beside it. The model holds the first three
    # amounts of each as one total, or takes the second from the first.
    #   £2,867.52 + £8,431.87 + £253.94 + £27,631.21 + £20,815.46
    #   £6,818.70 + £2,607.31 + £1,195.98 + £22,394.31 + £66,983.70
    #   £21,181.40 - £5,751.80 + £29,807.64 + £54,762.76
    #   £34,372.42 - £762.00 - £1,700.94 + £68,090.52
    #   £24,584.25 + £45,064.59 - £1,805.06 - £7,843.78
    pay, pension = "employment_income", "private_pension_income"
    people = [
        (
            60_000,
            {
                "statutory_sick_pay": 2_867.52,
                "statutory_maternity_pay": 8_431.87,
                "statutory_paternity_pay": 253.94,
                pay: 27_631.21,
                pension: 20_815.46,
            },
        ),
        (
            100_000,
            {
                "widowed_parents_allowance": 6_818.70,
                "esa_contrib_reported": 2_607.31,
                "jsa_contrib_reported": 1_195.98,
                pay: 22_394.31,
                pension: 66_983.70,
            },
        ),
        (
            100_000,
            {
                "dividend_income": 21_181.40,
                "deficiency_relief": 5_751.80,
                pay: 29_807.64,
                pension: 54_762.76,
            },
        ),
        (
            100_000,
            {
                pay: 34_372.42,
                "employment_expenses": 762.00,
                "payroll_giving": 1_700.94,
                pension: 68_090.52,
            },
        ),
        (
            60_000,
            {
                pay: 24_584.25,
                pension: 45_064.59,
                "employee_pension_contributions": 1_805.06,
                "personal_pension_contributions": 7_843.78,
            },
        ),
    ]
    limits = [limit for limit, _ in people]
    families = [([member], {}) for _, member in people]
    simulation = simulate(2025, families)
    income = simulation.calculate("adjusted_net_income", 2025)
    np.testing.assert_array_equal(income, limits)


def test_an_entered_total_is_kept():
    # £5,000 entered as the total of statutory pay stands in place of the £10.10
    # and £20.20 entered as its parts, and so does a total a penny from them.
    parts = {"statutory_sick_pay": 10.10, "statutory_maternity_pay": 20.20}
    families = [
        ([{"employment_income": 1_000, "employment_benefits": total, **parts}], {})
        for total in (5_000, 30.31)
    ]
    simulation = simulate(2025, families)
    pay = simulation.calculate("taxable_employment_income", 2025)
    np.testing.assert_array_equal(pay, np.array([6_000, 1_030.31], dtype=np.float32))


def test_allowances_and_rent_a_room_leave_the_exact_limit():
    # Receipts of £48,620.51 less a profit of £47,883.58 are £736.93 of expenses,
    # so the £1,000 allowance takes £263.07 more: £12,000 + £47,883.58 - £263.07
    # - £997.82 of earlier losses + £41,377.31 = £100,000.
    # Room receipts of £19,923.74 are £12,423.74 over £7,500: £14,676.67 +
    # £42,291.42 + £12,423.74 + £30,608.17 = £100,000.
    families = [
        (
            [
                {
                    "employment_income": 12_000,
                    "self_employment_income": 47_883.58,
                    "self_employment_gross_receipts": 48_620.51,
                    "loss_relief": 997.82,
                    "private_pension_income": 41_377.31,
                },
                CHILD,
            ],
            {},
        ),
        (
            [
                {
                    "employment_income": 14_676.67,
                    "property_income": 42_291.42,
                    "rent_a_room_receipts": 19_923.74,
                    "private_pension_income": 30_608.17,
                },
                CHILD,
            ],
            {},
        ),
    ]
    simulation = simulate(2025, families)
    income = of_first_members(simulation, "adjusted_net_income", 2025, families)
    np.testing.assert_array_equal(income, [100_000, 100_000])


def test_a_gift_or_capped_pension_leaves_income_at_the_exact_limit():
    """2025-26. Each person's income after the gross gift, or after pension
    relief up to their earnings, is exactly £50,270 (£1,000 of savings
    allowance, or £500 a penny over) or £60,200 (1% of Child Benefit)."""

    def person(gift=0, pension=0, workplace=0, **incomes):
        return {
            **incomes,
            "gift_aid": gift,
            "personal_pension_contributions": pension,
            "employee_pension_contributions": workplace,
        }

    # £66,976.70 less £13,365.36 / 0.8.
    gift = person(
        13_365.36,
        employment_income=51_184.99,
        private_pension_income=14_791.71,
        savings_interest_income=1_000,
    )
    # £67,987.02 less £9,196.07 and £8,520.95.
    pensions = person(
        0,
        8_520.95,
        9_196.07,
        employment_income=39_548.54,
        dividend_income=27_438.48,
        savings_interest_income=1_000,
    )
    # Relief stops at £12,164.18 + £60,204.70 of earnings.
    capped = person(
        0,
        72_868.88,
        employment_income=12_164.18,
        self_employment_income=60_204.70,
        private_pension_income=49_270,
        savings_interest_income=1_000,
    )
    people = [gift, pensions, capped]
    people += [
        {**p, "savings_interest_income": 1_000.01} for p in (gift, pensions, capped)
    ]
    families = [([member], {}) for member in people]
    simulation = simulate(2025, families)
    allowance = simulation.calculate("savings_allowance", 2025)
    assert allowance.tolist() == [1_000] * 3 + [500] * 3
    # Relief stops at £12,294.89 + £44,526.85, which leaves the £60,200 pension.
    charged = person(
        0,
        57_321.74,
        employment_income=12_294.89,
        self_employment_income=44_526.85,
        private_pension_income=60_200,
    )
    families = [([charged, CHILD], {})]
    simulation = simulate(2025, families)
    # 1% of £26.05 x 52, in whole pounds.
    assert of_first_members(simulation, "CB_HITC", 2025, families).tolist() == [13]


def test_a_reform_to_the_taxable_benefits_listed_is_followed():
    class only_jobseekers_allowance(Reform):
        def apply(self):
            self.get_variable("taxable_social_security_income").adds = [
                "jsa_contrib_reported"
            ]

    member = {"jsa_contrib_reported": 100.10, "widowed_parents_allowance": 500.50}
    simulation = simulate(2025, [([member], {})], only_jobseekers_allowance)
    taxable = simulation.calculate("taxable_social_security_income", 2025)
    np.testing.assert_allclose(taxable, [100.10], atol=0.001)


def test_a_reformed_limit_holds_at_the_exact_amount():
    reform = Reform.from_dict(
        {
            "gov.hmrc.tax_free_childcare.income.income_limit": {
                "2026-01-01.2027-12-31": 120_000
            }
        },
        country_id="uk",
    )
    families, expected = [], []
    for pence, within in ((12_000_000, True), (12_000_001, False)):
        for incomes in three_incomes(pence):
            families.append(([incomes, CHILD], {}))
            expected.append(within and incomes["employment_income"] >= 10_574.72)
    simulation = simulate(2026, families, reform)
    result = of_first_members(
        simulation, "tax_free_childcare_meets_income_requirements", 2026, families
    )
    np.testing.assert_array_equal(result, expected)

    # A reform to no declaration weeks leaves no minimum income.
    reform = Reform.from_dict(
        {
            "gov.hmrc.tax_free_childcare.income.declaration_period_weeks": {
                "2026-01-01.2027-12-31": 0
            }
        },
        country_id="uk",
    )
    families = [([{"employment_income": 1}, CHILD], {})]
    simulation = simulate(2026, families, reform)
    result = of_first_members(
        simulation, "tax_free_childcare_meets_income_requirements", 2026, families
    )
    assert result.all()


def test_a_loss_and_another_family_leave_the_exact_limit_alone():
    # Pay £110,000.55 less a loss of £10,000.55 is £100,000. The second family,
    # with no income, is not eligible.
    families = [
        (
            [
                {"employment_income": pay, "trading_loss": 10_000.55},
                CHILD,
            ],
            {},
        )
        for pay in (110_000.54, 110_000.55, 110_000.56)
    ] + [([{"employment_income": 0}, CHILD], {})]
    simulation = simulate(2026, families)
    income = of_first_members(simulation, "adjusted_net_income", 2026, families)
    np.testing.assert_array_equal(
        income, np.array([99_999.99, 100_000, 100_000.01, 0], dtype=np.float32)
    )


def test_tax_charges_and_allowances_at_the_exact_limit():
    def person(pay, pension, third, name="property_income", **inputs):
        return (
            [
                {
                    "employment_income": pay,
                    "private_pension_income": pension,
                    name: third,
                    **inputs,
                }
            ],
            {},
        )

    families = [
        # £50,270 and £125,140: no income above the limit, so £1,000 and £500.
        person(23_090.80, 20_749.40, 6_429.80),
        person(14_633.70, 108_095.70, 2_410.60),
        # £200,000 of threshold income, and £270,000 with the employer's
        # contributions: not above £200,000, so no taper of the £60,000.
        person(26_808.40, 168_572.70, 4_618.90, employer_pension_contributions=70_000),
        # £200,000.01: tapered by half of £10,000.01, rounded down.
        person(164_588.70, 25_141.10, 10_270.21, employer_pension_contributions=70_000),
    ]
    simulation = simulate(2026, families)
    allowance = of_first_members(simulation, "savings_allowance", 2026, families)
    np.testing.assert_array_equal(allowance[:2], [1_000, 500])
    annual = of_first_members(simulation, "pension_annual_allowance", 2026, families)
    np.testing.assert_array_equal(annual[2:], [60_000, 55_000])


def test_child_benefit_charge_at_the_exact_step():
    # £60,200 is one whole £200 above £60,000, so the charge is 1%, and a penny
    # less is none. One child: £27.05 x 52 = £1,406 in whole pounds, 1% is £14.
    families = [
        (
            [
                {
                    "employment_income": 16_668.90,
                    "private_pension_income": 39_011.90,
                    "savings_interest_income": interest,
                },
                CHILD,
            ],
            {},
        )
        for interest in (4_519.19, 4_519.20, 4_519.21)
    ]
    simulation = simulate(2026, families)
    charge = of_first_members(simulation, "CB_HITC", 2026, families)
    np.testing.assert_array_equal(charge, [0, 14, 14])


def test_winter_fuel_payment_charge_at_the_exact_limit():
    # Total income of £35,000 does not exceed £35,000; £35,000.01 does.
    families = [
        (
            [
                {
                    "age": 75,
                    "state_pension_reported": 28_803.00,
                    "private_pension_income": 4_399.70,
                    "savings_interest_income": interest,
                }
            ],
            {},
        )
        for interest in (1_797.29, 1_797.30, 1_797.31)
    ]
    simulation = simulate(2025, families)
    charge = of_first_members(simulation, "winter_fuel_payment_charge", 2025, families)
    np.testing.assert_array_equal(charge, [0, 0, 200])


@pytest.mark.parametrize(
    "year, minimum_wage_pence",
    [(2018, 783), (2019, 821), (2021, 891), (2023, 1042)],
)
def test_pay_of_exactly_the_minimum_income_is_enough(year, minimum_wage_pence):
    # 16 hours a week at the minimum wage for 52 weeks "or more".
    minimum = minimum_wage_pence * 16 * 52
    families, expected = [], []
    for pence, enough in ((-1, False), (0, True), (1, True)):
        total = minimum + pence
        for step in range(0, 100, 4):
            pay = total - total * step // 100
            member = {
                "employment_income": pay / 100,
                "self_employment_income": (total - pay) / 100,
            }
            families.append(([member, CHILD], {}))
            expected.append(enough)
    simulation = simulate(year, families)
    for variable in (
        "tax_free_childcare_meets_income_requirements",
        "extended_childcare_entitlement_meets_income_requirements",
    ):
        result = of_first_members(simulation, variable, year, families)
        np.testing.assert_array_equal(result, expected, err_msg=variable)


@pytest.mark.parametrize("year, minimum_wage_pence", [(2023, 1042), (2026, 1271)])
def test_a_large_loss_leaves_the_minimum_income_where_it_is(year, minimum_wage_pence):
    # Pay set against a loss of £57,000 to £88,000, so adjusted net income stays
    # under £100,000. In 32 bits, £78,611.09 - £69,941.66 comes out nearer
    # £8,669.44, the minimum for 2023-24, than the £8,669.43 it is.
    minimum = minimum_wage_pence * 16 * 52
    families, expected = [], []
    for pence, enough in ((-1, False), (0, True), (1, True)):
        for loss in (69_941_66, *range(57_000_00, 88_000_00, 31_013)):
            member = {
                "employment_income": (minimum + pence + loss) / 100,
                "self_employment_income": -loss / 100,
            }
            families.append(([member, CHILD], {}))
            expected.append(enough)
    simulation = simulate(year, families)
    for variable in (
        "tax_free_childcare_meets_income_requirements",
        "extended_childcare_entitlement_meets_income_requirements",
    ):
        result = of_first_members(simulation, variable, year, families)
        np.testing.assert_array_equal(result, expected, err_msg=variable)


def test_an_entered_expected_income_still_counts():
    # 13 weeks at 16 hours and £12.71 is £2,643.68.
    families = [
        ([{"employment_income": 0, EXPECTED: income}, CHILD], {})
        for income in (2_643.67, 2_643.68)
    ]
    simulation = simulate(2026, families)
    result = of_first_members(
        simulation, "tax_free_childcare_meets_income_requirements", 2026, families
    )
    np.testing.assert_array_equal(result, [False, True])


@pytest.mark.parametrize("year, threshold", [(2020, 7_248), (2026, 10_572)])
def test_a_couple_earning_exactly_the_threshold_is_exempt_from_the_cap(year, threshold):
    # 16 hours at £8.72 (2020) or £12.71 (2026) x 52 / 12, rounded down to
    # £604 or £881 a month. Nobody here earns enough to pay tax or National
    # Insurance, so earned income is the pay itself.
    families = [
        (
            [
                {"employment_income": first / 100},
                {
                    "employment_income": second / 100,
                    "statutory_sick_pay": third / 100,
                },
            ],
            {},
        )
        for pence in (-1, 0, 1)
        for first, second, third in splits(threshold * 100 + pence)
    ]
    simulation = simulate(year, families)
    exempt = simulation.calculate("is_uc_benefit_cap_exempt_earnings", year)
    np.testing.assert_array_equal(exempt, [False] * 60 + [True] * 120)


def test_the_benefit_cap_spares_a_couple_earning_exactly_the_threshold():
    # £8,700.10 + £1,329.00 + £542.90 = £10,572.00.
    children = [{"age": age} for age in (5, 6, 7, 8)]
    home = {"rent": 24_000, "tenure_type": "RENT_PRIVATELY"}
    families = [
        (
            [
                {"employment_income": pay},
                {"employment_income": 1_329.00, "statutory_sick_pay": 542.90},
                *children,
            ],
            home,
        )
        for pay in (8_700.09, 8_700.10)
    ]
    simulation = simulate(2026, families)
    reduction = simulation.calculate("benefit_cap_reduction", 2026)
    assert reduction[0] > 0
    assert reduction[1] == 0


def test_property_loss_offsets_rent_a_room_profit_before_the_zero_floor():
    # ITTOIA 2005 s. 797 brings the excess over £7,500 into the same
    # business. After a £3,000 loss, only receipts above £10,500 leave profit.
    families = [
        ([{"property_income": -3_000, "rent_a_room_receipts": rent}], {})
        for rent in (9_000, 10_499.99, 10_500, 10_500.01)
    ]
    simulation = simulate(2026, families)
    profit = simulation.calculate("taxable_property_income", 2026)
    assert profit == pytest.approx([0, 0, 0, 0.01], abs=0.01)
    np.testing.assert_array_equal(profit > 0, [False, False, False, True])


def test_childcare_minimum_with_losses_up_to_120_000():
    # £10.42 x 16 x 52 = £8,669.44. Hold adjusted income below the separate
    # £100,000 ceiling so that even the largest salaries test the minimum.
    losses = np.random.default_rng(3292).integers(1, 12_000_001, size=999)
    families = [
        (
            [
                {
                    "employment_income": (866_944 + loss + offset) / 100,
                    "self_employment_income": -loss / 100,
                    "adjusted_net_income": 50_000,
                },
                CHILD,
            ],
            {},
        )
        for loss in (*losses, 12_000_000)
        for offset in (-1, 0, 1)
    ]
    simulation = simulate(2023, families)
    for variable in (
        "tax_free_childcare_meets_income_requirements",
        "extended_childcare_entitlement_meets_minimum_income",
    ):
        result = of_first_members(simulation, variable, 2023, families)
        np.testing.assert_array_equal(result, [False, True, True] * 1_000)


def test_foster_pay_keeps_both_possible_pennies():
    from policyengine_core.periods import period

    from policyengine_uk.utils.childcare import _ChildcareIncome
    from policyengine_uk.utils.single_precision import (
        exact_amount_if_unique,
        exact_difference,
        whole_pence,
    )

    sim = simulate(2026, [([{"employment_income_before_lsr": 150_000.01}], {})])
    person = sim.populations["person"]
    for lowest, penny in [(None, 2), ("employment_income_before_lsr", 1)]:
        amounts = _ChildcareIncome(person, sim.tax_benefit_system.parameters, lowest)
        pay = amounts("employment_income_before_lsr", period(2026))
        assert "employment_income_before_lsr" in amounts.open_pennies
        assert whole_pence(exact_amount_if_unique(pay))[0] == 15_000_000 + penny
        assert whole_pence(exact_difference(pay, 50_000.01))[0] == 9_999_999 + penny


def test_foster_pension_at_the_income_limit():
    from policyengine_core.periods import period

    from policyengine_uk.utils.childcare import foster_income_pence

    # £150,000.01 and .02 share a float32. Reg 14 admits the higher
    # reading after £50,000.03 or .02 of contributions, but not .01.
    families = [
        (
            [
                {
                    "is_foster_parent": True,
                    "employment_income": 150_000.01,
                    "employee_pension_contributions": pension,
                },
                {
                    "age": 3,
                    "date_of_birth": 20230115,
                    "is_looked_after_by_local_authority": True,
                    "foster_child_work_agreed_for_free_hours": True,
                },
            ],
            {},
        )
        for pension in (50_000.03, 50_000.02, 50_000.01)
    ]
    sim = simulate(2026, families)
    low, high = foster_income_pence(
        sim.populations["person"], period(2026), sim.tax_benefit_system.parameters
    )
    np.testing.assert_array_equal(low[::2], [9_999_998, 9_999_999, 10_000_000])
    np.testing.assert_array_equal(high[::2], [9_999_999, 10_000_000, 10_000_001])
    awards = sim.calculate("extended_childcare_entitlement_per_child", 2026)
    assert awards[1::2] == pytest.approx([15 * 38 * 6.61] * 2 + [0], abs=0.01)
