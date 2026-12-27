"""SMI limits and deductions belong to the individual owner family."""

import pytest
from policyengine_uk import Simulation

SMI = "support_for_mortgage_interest_"


def loans(families, homes, year=2026, region="SOUTH_EAST", reform=None):
    people, units, households = {}, {}, {}
    for name, age, debt, person, family in families:
        people[name] = {
            key: {year: value} for key, value in dict(age=age, **person).items()
        }
        units[name] = {
            "members": [name],
            "would_claim_uc": {year: name == "uc"},
            "would_claim_pc": {year: age >= 65},
            "would_claim_housing_benefit": {year: False},
            SMI + "loan_capital": {year: debt},
            **{key: {year: value} for key, value in family.items()},
        }
    for members in homes:
        households[members[0]] = {
            "members": members,
            "region": {year: region},
            "tenure_type": {year: "OWNED_WITH_MORTGAGE"},
            "mortgage_debt": {year: 200_000},
        }
    sim = Simulation(
        situation=dict(people=people, benunits=units, households=households),
        reform=reform,
    )
    return sim.calculate(SMI + "loan", year).tolist()


UC = ("uc", 40, 200_000, {}, {})
PC = ("pc", 75, 200_000, {}, {SMI + "higher_limit_override": 1})


def test_retained_limit_does_not_change_another_household():
    # 3.66% of £200,000 for each, whether simulated alone or together.
    assert loans([UC], [["uc"]]) == [7320]
    assert loans([PC], [["pc"]]) == [7320]
    assert loans([UC, PC], [["uc"], ["pc"]]) == [7320, 7320]


def test_joint_tenant_of_only_one_owner():
    first = ("first", 75, 100_000, {}, {"share_of_household_rent": 0.5})
    worker = (
        "worker",
        35,
        0,
        {"employment_income": 40_000, "weekly_hours": 35},
        {"share_of_household_rent": 0.5},
    )
    # Only the second owner bears £131.45 per week.
    assert loans([first, PC, worker], [["first", "pc", "worker"]]) == pytest.approx(
        [3660, 7320 - 52 * 131.45, 0], abs=0.001
    )


@pytest.mark.parametrize("support", [False, True])
def test_under_25_esa(support):
    owner = ("owner", 75, 100_000, {}, {})
    son = (
        "son",
        23,
        0,
        {
            "esa_income_reported": 3700,
            "esa_includes_support_component": support,
            "smi_esa_assessment_phase": not support,
        },
        {"claimant_or_partner_esa_income": 3700, "esa_income": 3700},
    )
    assert loans([owner, son], [["owner", "son"]], 2025) == pytest.approx(
        [3660 - (52 * 19.65 if support else 0), 0], abs=0.001
    )


@pytest.mark.parametrize("away", [False, True])
def test_operations_do_not_exempt_a_normally_resident_son(away):
    son = (
        "son",
        35,
        0,
        {
            "employment_income": 40_000,
            "weekly_hours": 40,
            "is_away_on_armed_forces_operations": away,
        },
        {},
    )
    assert loans([PC, son], [["pc", "son"]]) == pytest.approx(
        [7320 - 52 * 131.45, 0], abs=0.001
    )


@pytest.mark.parametrize(
    "award",
    [
        "income_support",
        "claimant_or_partner_jsa_income",
        "claimant_or_partner_esa_income",
    ],
)
@pytest.mark.parametrize("operations", [True, False], ids=["operations", "assessment"])
def test_legacy_owner_exemptions(award, operations):
    owner = ("owner", 50, 200_000, {}, {award: 4000})
    if operations:
        son = (
            "son",
            30,
            0,
            {
                "employment_income": 40_000,
                "weekly_hours": 40,
                "is_away_on_armed_forces_operations": True,
            },
            {},
        )
    else:
        son = (
            "son",
            22,
            0,
            {
                "esa_income_reported": 3700,
                "esa_includes_support_component": False,
                "smi_esa_assessment_phase": True,
            },
            {"claimant_or_partner_esa_income": 3700, "esa_income": 3700},
        )
    # IS Sch 3 para 18(7), JSA Sch 2 para 17(7), ESA Sch 6 para 19(7).
    # £200,000 × 3.66%, less 52 × £126.65 only for the worker.
    expected = 734.20 if operations else 7320
    assert loans([owner, son], [["owner", "son"]], 2025) == pytest.approx(
        [expected, 0], abs=0.001
    )


def test_adult_son_with_own_share_of_debt_is_a_co_owner():
    mother = ("mother", 55, 200_000, {}, {"income_support": 4000})
    son = ("son", 30, 100_000, {"employment_income": 40_000, "weekly_hours": 40}, {})
    # No £131.45 weekly deduction from the mother's loan.
    assert loans([mother, son], [["mother", "son"]]) == [7320, 0]


@pytest.mark.parametrize("age", [18, 19, 24, 30])
@pytest.mark.parametrize(
    "pay, weekly", [(9_000, 20.40), (11_000, 46.85), (35_000, 131.45)]
)
@pytest.mark.parametrize("full_time", [True, False, None])
@pytest.mark.parametrize("enrolled", [True, False])
def test_owner_student(age, pay, weekly, full_time, enrolled):
    owner = ("owner", 75, 78_000, {}, {})
    facts = {"employment_income": pay, "weekly_hours": 35}
    if enrolled:
        facts["current_education"] = "TERTIARY"
    if full_time is not None:
        facts["is_in_full_time_education"] = full_time
    adult = ("adult", age, 0, facts, {})
    # SPC Sch II para 14(7)(c). The first band ends at £192 a week.
    expected = max(0, 78_000 * 0.0366 - (0 if full_time else 52 * weekly))
    assert loans([owner, adult], [["owner", "adult"]]) == pytest.approx(
        [expected, 0], abs=0.001
    )


def test_work_related_activity_group_without_assessment_entry():
    owner = ("owner", 50, 26_000, {}, {"income_support": 4000})
    adult = (
        "adult",
        23,
        0,
        {"esa_income_reported": 3700, "esa_includes_support_component": False},
        {"claimant_or_partner_esa_income": 3700, "esa_income": 3700},
    )
    # £26,000 × 3.66% = £951.60, exhausted by £19.65 × 52.
    assert loans([owner, adult], [["owner", "adult"]], 2025) == [0, 0]


@pytest.mark.parametrize(
    "age, assessment, expected",
    [(24, True, 3660), (24, False, 2638.20), (25, True, 2638.20)],
)
def test_esa_assessment_age_limit(age, assessment, expected):
    owner = ("owner", 50, 100_000, {}, {"income_support": 4000})
    adult = (
        "adult",
        age,
        0,
        {
            "esa_income_reported": 3700,
            "esa_includes_support_component": False,
            "smi_esa_assessment_phase": assessment,
        },
        {"claimant_or_partner_esa_income": 3700, "esa_income": 3700},
    )
    # £3,660 less £19.65 × 52 unless both conditions hold.
    assert loans([owner, adult], [["owner", "adult"]], 2025) == pytest.approx(
        [expected, 0], abs=0.001
    )


@pytest.mark.parametrize("age", [18, 19])
def test_working_school_leaver_in_owner_family(age):
    sim = Simulation(
        situation={
            "people": {
                "owner": {"age": {2026: 75}},
                "adult": {
                    "age": {2026: age},
                    "employment_income": {2026: 35_000},
                    "weekly_hours": {2026: 35},
                },
            },
            "benunits": {
                "family": {
                    "members": ["owner", "adult"],
                    "would_claim_pc": {2026: True},
                    SMI + "loan_capital": {2026: 78_000},
                }
            },
            "households": {
                "home": {
                    "members": ["owner", "adult"],
                    "tenure_type": {2026: "OWNED_WITH_MORTGAGE"},
                }
            },
        }
    )
    assert sim.calculate(
        SMI + "non_dependant_deductions", 2026
    ).item() == pytest.approx(52 * 131.45, abs=0.001)
    assert sim.calculate(SMI + "loan", 2026).item() == 0


@pytest.mark.parametrize(
    "region, debt, age, assessment, expected",
    [
        ("SOUTH_EAST", 26_000, 23, False, 0),
        ("SOUTH_EAST", 57_000, 23, False, 241.60),
        ("SOUTH_EAST", 200_000, 23, False, 1_474.77),
        ("NORTHERN_IRELAND", 26_000, 23, False, 0),
        ("NORTHERN_IRELAND", 57_000, 23, False, 500.06),
        ("NORTHERN_IRELAND", 200_000, 23, False, 3_052.43),
        ("SOUTH_EAST", 26_000, 23, True, 224.21),
        ("SOUTH_EAST", 26_000, 24, False, 0),
        ("SOUTH_EAST", 26_000, 24, True, 224.21),
        ("SOUTH_EAST", 26_000, 25, True, 0),
    ],
)
def test_esa_owner_before_uc_migration(region, debt, age, assessment, expected):
    # max(0, debt × 3.66% less £20.40 × 52 unless exempt) × 86 or 178 / 365.
    owner = esa_family("owner", 50, debt)
    adult = esa_family("adult", age, assessment=assessment)
    assert loans([owner, adult], [["owner", "adult"]], region=region)[
        0
    ] == pytest.approx(expected, abs=0.01)


def esa_family(name, age, debt=0, assessment=False):
    return (
        name,
        age,
        debt,
        {"esa_income_reported": 3700, "smi_esa_assessment_phase": assessment},
        {
            "would_claim_uc_at_legacy_closure": not debt,
            "claimant_or_partner_esa_income": 3700,
            "esa_income": 3700,
        },
    )


def test_esa_owner_two_adults_moving_to_uc():
    families = [
        esa_family("owner", 50, 200_000),
        esa_family("a", 23),
        esa_family("b", 24),
    ]
    # (£7,320 - 2 × £1,060.80) × 86 / 365.
    assert loans(families, [["owner", "a", "b"]])[0] == pytest.approx(
        1_224.83, abs=0.01
    )


def test_esa_owner_and_pension_credit_co_owner_at_closure():
    # Only the ESA owner loses half the weekly £20.40 before closure.
    families = [esa_family("owner", 50, 200_000), PC, esa_family("adult", 23)]
    assert loans(families, [["owner", "pc", "adult"]])[:2] == pytest.approx(
        [1_599.74, 7_320], abs=0.01
    )


def test_esa_owner_claiming_uc_at_closure():
    owner = esa_family("owner", 50, 200_000)
    owner[4]["would_claim_uc_at_legacy_closure"] = True
    assert loans([owner, esa_family("adult", 23)], [["owner", "adult"]])[
        0
    ] == pytest.approx(7_320, abs=0.01)


@pytest.mark.parametrize("year, expected", [(2025, 6_298.20), (2027, 0)])
def test_esa_owner_outside_closure_year(year, expected):
    families = [esa_family("owner", 50, 200_000), esa_family("adult", 23)]
    assert loans(families, [["owner", "adult"]], year)[0] == pytest.approx(
        expected, abs=0.01
    )


def test_partner_is_not_a_non_dependant_at_esa_closure():
    sim = Simulation(
        situation={
            "people": {
                "owner": {
                    "is_claimant_or_partner": {2026: True},
                    "age": {2026: 50},
                    "esa_income_reported": {2026: 3700},
                },
                "partner": {"is_claimant_or_partner": {2026: True}, "age": {2026: 23}},
            },
            "benunits": {
                "couple": {
                    "members": ["owner", "partner"],
                    "would_claim_uc": {2026: False},
                    "would_claim_uc_at_legacy_closure": {2026: False},
                    "claimant_or_partner_esa_income": {2026: 3700},
                    SMI + "loan_capital": {2026: 26_000},
                }
            },
            "households": {"home": {"members": ["owner", "partner"]}},
        }
    )
    assert sim.calculate(SMI + "loan", 2026).item() == pytest.approx(224.21, abs=0.01)


@pytest.mark.parametrize(
    "report",
    ["income_support_reported", "jsa_income_reported", "child_tax_credit_reported"],
)
@pytest.mark.parametrize(
    "region, debt, days",
    [
        ("SOUTH_EAST", 26_000, 86),
        ("SOUTH_EAST", 57_000, 86),
        ("SOUTH_EAST", 200_000, 86),
        ("NORTHERN_IRELAND", 200_000, 178),
    ],
)
def test_esa_owner_with_under_25_on_uc_all_year(report, region, debt, days):
    owner = esa_family("owner", 50, debt)
    adult = ("adult", 24, 0, {report: 3700}, {"would_claim_uc_at_legacy_closure": True})
    # ESA Schedule 6 paragraph 19(7)(ha) exempts the adult on every payable day.
    loan = loans([owner, adult], [["owner", "adult"]], region=region)[0]
    assert loan == pytest.approx(round(debt * 0.0366 * days / 365, 2), abs=0.01)


def test_esa_owner_with_reformed_closure_on_1_january_2028():
    families = [esa_family("owner", 50, 200_000), esa_family("adult", 24)]
    reform = {
        "gov.dwp.ESA.income.awards_payable.great_britain": {"2026-07-01.2027-12-31": 1}
    }
    # The adult moves to UC only after the owner's 270 payable days.
    loan = loans(families, [["owner", "adult"]], 2027, reform=reform)[0]
    assert loan == pytest.approx(4_590.05, abs=0.01)


@pytest.mark.parametrize("region", ["SOUTH_EAST", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("debt", [15_000, 26_000])
@pytest.mark.parametrize("age", [24, 25])
@pytest.mark.parametrize("year", [2025, 2026])
def test_assessment_ends_without_uc_for_pension_credit_owner(region, debt, age, year):
    owner = ("owner", 75, debt, {}, {})
    adult = esa_family("adult", age, assessment=True)
    adult[4]["would_claim_uc_at_legacy_closure"] = False
    # Only an under-25 in assessment all year avoids the annual deduction.
    # In 2026 the deduction exhausts either debt's interest, as on main.
    expected = debt * 0.0366 if age < 25 and year == 2025 else 0
    assert loans([owner, adult], [["owner", "adult"]], year, region)[
        0
    ] == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("region", ["SOUTH_EAST", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("age", [24, 25])
@pytest.mark.parametrize("year", [2025, 2026])
@pytest.mark.parametrize(
    "months, expected",
    [(0, 1_830), (2, 3_050), (3, 3_660), (5, 4_880), (8, 6_710), (9, 7_320)],
)
def test_esa_wait_continues_on_move_to_uc(region, age, year, months, expected):
    owner = esa_family("owner", age, 200_000)
    owner[4]["would_claim_uc_at_legacy_closure"] = True
    owner[4][SMI + "months_on_benefit"] = months
    # £610 per month after nine months on ESA and UC together (regulation 21(5)).
    assert loans([owner], [["owner"]], year, region)[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize(
    "report", ["esa_income_reported", "income_support_reported", "jsa_income_reported"]
)
@pytest.mark.parametrize("year", [2025, 2026])
@pytest.mark.parametrize(
    "months, expected", [(0, 1_830), (1, 2_440), (2, 3_050), (9, 7_320)]
)
def test_the_older_wait_continues_whichever_claim_is_entered(
    report, year, months, expected
):
    """An owner who claims Universal Credit, the default, and reports the older award
    that came before waits 273 days from its start too (regulation 21(5))."""
    owner = (
        "owner",
        50,
        200_000,
        {report: 3700},
        {"would_claim_uc": True, SMI + "months_on_benefit": months},
    )
    assert loans([owner], [["owner"]], year)[0] == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("region", ["SOUTH_EAST", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("debt", [15_000, 26_000])
@pytest.mark.parametrize("pay", [0, 3_000])
def test_under_25_who_earns_after_assessment(region, debt, pay):
    """Universal Credit exempts an under-25 only without earnings. With £3,000 the law
    leaves £129.35 to £464.07 of these loans. The annual deduction leaves none, as
    on main, and the exemption for the whole year would leave all of it."""
    owner = ("owner", 75, debt, {}, {})
    adult = esa_family("adult", 24, assessment=True)
    adult[3]["employment_income"] = pay
    adult[4]["would_claim_uc_at_legacy_closure"] = True
    loan = loans([owner, adult], [["owner", "adult"]], region=region)[0]
    assert loan == pytest.approx(0 if pay else debt * 0.0366, abs=0.01)
