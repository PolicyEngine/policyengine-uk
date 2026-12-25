"""Annual earnings periods under National Insurance Contributions Act 2022 s.8."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

VETERAN = "claims_veteran_employer_ni_relief"
SITE = "claims_special_tax_site_employer_ni_relief"


def job(year=2025, pay=30_000, age=35, reform=None, **inputs):
    person = {"age": age, "employment_income": pay, **inputs}
    return Simulation(
        reform=reform,
        situation={
            "people": {"worker": {key: {year: value} for key, value in person.items()}},
            "benunits": {"unit": {"members": ["worker"]}},
            "households": {"home": {"members": ["worker"], "region": {year: "LONDON"}}},
        },
    )


def test_veteran_on_30000_in_2025():
    assert job(**{VETERAN: True}).calculate("ni_class_1_employer", 2025)[0] == 0


def test_site_on_30000_in_2025():
    assert job(**{SITE: True}).calculate("ni_class_1_employer", 2025)[0] == 750


def test_no_claim():
    assert job().calculate("ni_class_1_employer", 2025)[0] == pytest.approx(
        3_750, abs=0.005
    )


@pytest.mark.parametrize("claim,limit", [(VETERAN, 50_270), (SITE, 25_000)])
@pytest.mark.parametrize("extra", [0, 1])
def test_annual_limit(claim, limit, extra):
    sim = job(pay=limit + extra, **{claim: True})
    assert sim.calculate("ni_class_1_employer", 2025)[0] == pytest.approx(0.15 * extra)
    assert sim.calculate("adjusted_employer_cost", 2025)[0] == pytest.approx(
        limit + 1.15 * extra, abs=0.005
    )


@pytest.mark.parametrize(
    "claim,year,expected",
    [
        (VETERAN, 2020, (25_000 - 169 * 52) * 0.138),
        (VETERAN, 2021, 0),
        (VETERAN, 2027, 0),
        (VETERAN, 2028, 3_000),
        (SITE, 2021, (25_000 - 170 * 52) * 0.138),
        (SITE, 2022, 0),
        (SITE, 2026, 0),
        (SITE, 2027, 0),
        (SITE, 2037, 0),
    ],
)
def test_relief_years(claim, year, expected):
    sim = job(year, pay=25_000, **{claim: True})
    assert sim.calculate("ni_class_1_employer", year)[0] == pytest.approx(
        expected, abs=0.005
    )


@pytest.mark.parametrize("claim", [VETERAN, SITE])
def test_election_only_for_supplied_year(claim):
    sim = job(**{claim: True})
    assert sim.calculate(claim, 2025)[0]
    assert not sim.calculate(claim, 2026)[0]
    assert not sim.calculate(claim, 2024)[0]


@pytest.mark.parametrize(
    "age,apprentice,veteran", [(20, False, False), (24, True, False), (35, False, True)]
)
def test_site_does_not_displace_or_stack_with_higher_limit(age, apprentice, veteran):
    sim = job(
        age=age, pay=60_000, is_apprentice=apprentice, **{SITE: True, VETERAN: veteran}
    )
    # The existing age thresholds use £966.73 x 52.
    limit = 50_270 if veteran else 966.73 * 52
    assert sim.calculate("ni_class_1_employer", 2025)[0] == pytest.approx(
        (60_000 - limit) * 0.15, abs=0.005
    )


def test_site_changes_only_employer_side():
    sim = job(**{SITE: True})
    assert sim.calculate("employer_cost", 2025)[0] == 30_750
    assert sim.calculate("ni_class_1_employee", 2025)[0] == pytest.approx(
        (30_000 - 241.73 * 52) * 0.08, abs=0.005
    )


def test_veteran_salary_sacrifice_excess_below_limit():
    sim = job(salary_sacrifice_pension_ni_excess=1_000, **{VETERAN: True})
    assert sim.calculate("salary_sacrifice_pension_ni_employer", 2025)[0] == 0


def test_after_last_possible_site_claim():
    sim = job(2038, pay=25_000, **{SITE: True})
    # Even a job begun on 30 September 2034 has exhausted its three years.
    assert sim.calculate("ni_class_1_employer_threshold", 2038)[0] < 25_000


@pytest.mark.parametrize(
    "claims,cost", [({}, 33_750), ({VETERAN: True}, 30_000), ({SITE: True}, 30_750)]
)
def test_reported_cost(claims, cost):
    sim = job(**claims)
    for variable in ("employer_cost", "adjusted_employer_cost"):
        assert sim.calculate(variable, 2025)[0] == cost


@pytest.mark.parametrize(
    "claims,parameter,value,cost,limit,rate",
    [
        ({}, "employer_scale[1].rate", 0.16, 33_750, 5_000, 0.16),
        ({VETERAN: True}, "employer_scale[1].rate", 0.16, 30_000, 50_270, 0.16),
        ({SITE: True}, "employer_scale[1].rate", 0.16, 30_750, 25_000, 0.16),
        (
            {SITE: True, VETERAN: True},
            "employer_scale[1].rate",
            0.16,
            30_000,
            50_270,
            0.16,
        ),
        (
            {VETERAN: True},
            "thresholds.veteran_upper_secondary_threshold",
            0,
            30_000,
            5_000,
            0.15,
        ),
        (
            {SITE: True},
            "thresholds.special_tax_site_upper_secondary_threshold",
            28_000,
            30_750,
            28_000,
            0.15,
        ),
    ],
)
def test_fixed_cost(claims, parameter, value, cost, limit, rate):
    reform = {f"gov.hmrc.national_insurance.class_1.{parameter}": {"2026": value}}
    sim = job(2026, reform=reform, **claims)
    # Solve pay + rate * max(pay - limit, 0) = baseline cost.
    pay = min(cost, (cost + rate * limit) / (1 + rate))
    for variable, expected in {
        "employment_income": pay,
        "employer_ni_fixed_employer_cost_change": pay - 30_000,
        "ni_class_1_employer": cost - pay,
        "baseline_employer_cost": cost,
        "adjusted_employer_cost": cost,
        "employer_cost": cost,
        "ni_class_1_employee": (pay - 241.73 * 52) * 0.08,
    }.items():
        assert sim.calculate(variable, 2026)[0] == pytest.approx(expected, abs=0.005), (
            variable
        )


def test_site_cap_crossing():
    sim = job(
        2029,
        pay=24_000,
        pension_contributions_via_salary_sacrifice=5_000,
        employer_pension_contributions=5_000,
        reform={
            "gov.contrib.behavioral_responses.salary_sacrifice_broad_base_haircut_rate": {
                "2029": 0
            }
        },
        **{SITE: True},
    )
    # £3,000 above the cap takes NIC earnings to £27,000.
    assert sim.calculate("salary_sacrifice_pension_ni_employer", 2029)[0] == 300
    assert sim.calculate("adjusted_employer_cost", 2029)[0] == 29_300


def test_site_instructions_cover_separate_contributor():
    sim = job()
    guidance = sim.tax_benefit_system.get_variable(SITE).documentation
    assert "secondary contributor" in guidance
    assert "business premises" in guidance
    assert "employment by the contributor" in guidance
    assert sim.calculate("ni_class_1_employer", 2025)[0] == pytest.approx(
        3_750, abs=0.005
    )
