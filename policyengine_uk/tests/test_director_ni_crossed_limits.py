"""SSCBA 1992 ss. 6(1)(a) and 8(1) apply in that order."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

SCHEDULES = {
    2022: ("full_year_category_a_2022_23", 11_908, 0.1273, 0.0273),
    2023: ("full_year_category_a_2023_24", 12_570, 0.115, 0.02),
}
LIMITS = [
    amount + penny
    for amount in (0, 10_000, 11_908, 12_570, 50_270)
    for penny in (-0.01, 0, 0.01)
    if amount + penny >= 0
]


def employees(year, upper, pay, excess=0):
    schedule = SCHEDULES[year][0]
    path = f"gov.hmrc.national_insurance.class_1.directors.{schedule}.employee_scale"
    people, units, homes = {}, {}, {}
    for region in ("LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"):
        members = []
        for i, earnings in enumerate([*pay, 30_000]):
            name = f"{region}_{i}"
            members.append(name)
            people[name] = {
                "age": {year: 40},
                "employment_income": {year: earnings},
                "salary_sacrifice_pension_ni_excess": {year: excess},
            }
            if i < len(pay):
                people[name]["is_full_year_category_a_director"] = {year: True}
            units[name] = {"members": [name]}
        homes[region] = {"members": members, "region": {year: region}}
    return Simulation(
        situation={"people": people, "benunits": units, "households": homes},
        reform={f"{path}[2].threshold": {f"{year}-01-01.2100-12-31": upper}},
    )


@pytest.mark.parametrize(
    "year,upper,charge,ordinary",
    [
        (2022, 10_000, 546, 2665.90),
        (2022, 0, 819, 2665.90),
        (2023, 10_000, 400, 2091.6048),
        (2023, 0, 600, 2091.6048),
    ],
)
def test_director_scale_reform_changes_only_the_declared_route(
    year, upper, charge, ordinary
):
    sim = employees(year, upper, [30_000])
    assert sim.calculate("ni_class_1_employee", year).tolist() == pytest.approx(
        [charge, ordinary] * 4, abs=0.01
    )


@pytest.mark.parametrize("year", SCHEDULES)
@pytest.mark.parametrize("upper", LIMITS)
def test_annual_bands(year, upper):
    _, primary, main, extra = SCHEDULES[year]
    sim = employees(year, upper, LIMITS)
    for component, expected in (
        ("primary", [main * max(0, min(pay, upper) - primary) for pay in LIMITS]),
        (
            "additional",
            [extra * max(0, pay - upper) if pay > primary else 0 for pay in LIMITS],
        ),
    ):
        actual = sim.calculate(f"ni_class_1_employee_{component}", year)
        for group in actual.reshape(4, -1):
            assert group[:-1].tolist() == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("year", SCHEDULES)
def test_liability_starts_above_primary_threshold(year):
    _, primary, _, extra = SCHEDULES[year]
    sim = employees(year, 10_000, [primary - 0.01, primary, primary + 0.01])
    assert sim.calculate("ni_class_1_employee", year)[:3].tolist() == pytest.approx(
        [0, 0, (primary + 0.01 - 10_000) * extra], abs=0.01
    )


@pytest.mark.parametrize("year,charge", [(2022, 546), (2023, 400)])
def test_esa_deducts_annual_charge(year, charge):
    sim = employees(year, 10_000, [30_000])
    assert sim.calculate("esa_exempt_work_earnings", year)[0] == pytest.approx(
        (30_000 - 3486 - charge) / 52, abs=0.01
    )


@pytest.mark.parametrize("year", SCHEDULES)
def test_sacrifice_excess_crosses_liability_threshold(year):
    _, primary, _, extra = SCHEDULES[year]
    sim = employees(year, 10_000, [primary, 30_000], excess=1000)
    # No charge at the primary threshold. At £30,000 only the excess is new.
    assert sim.calculate("salary_sacrifice_pension_ni_employee", year)[
        :2
    ].tolist() == pytest.approx(
        [(primary + 1000 - 10_000) * extra, 1000 * extra], abs=0.01
    )
