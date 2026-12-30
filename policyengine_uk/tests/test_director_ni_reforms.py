"""Director reforms keep the declared bands and the annual liability test."""

import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def scale_path(year):
    schedule = f"full_year_category_a_{year}_{year - 1999}"
    return f"gov.hmrc.national_insurance.class_1.directors.{schedule}.employee_scale"


def appended_band(start, rate):
    class AppendBand(Reform):
        def apply(self):
            directors = self.parameters.gov.hmrc.national_insurance.class_1.directors
            scale = directors.full_year_category_a_2022_23.employee_scale
            band = scale.brackets[-1].clone()
            band.parent = scale
            scale.brackets.append(band)
            band.threshold.update(period="year:2022:50", value=start)
            band.rate.update(period="year:2022:50", value=rate)

    return AppendBand


AppendBand = appended_band(100_000, 0.05)


def london(year, reform, *families):
    people, units, homes = {}, {}, {}
    for i, family in enumerate(families):
        members = []
        for j, facts in enumerate(family):
            name = f"p{i}_{j}"
            members.append(name)
            person = {"age": 40, **facts}
            people[name] = {key: {year: value} for key, value in person.items()}
        units[str(i)] = {"members": members}
        homes[str(i)] = {"members": members, "region": {year: "LONDON"}}
    return Simulation(
        situation={"people": people, "benunits": units, "households": homes},
        reform=reform,
    )


def director(pay, **facts):
    return dict(is_full_year_category_a_director=True, employment_income=pay, **facts)


@pytest.mark.parametrize(
    "reform,charge",
    [
        ({scale_path(2022) + "[0].rate": {"2022": 0.05}}, 2303.1116),
        ({scale_path(2022) + "[0].threshold": {"2022": 1}}, 2303.1116),
        (AppendBand, 2303.1116),
        (
            {
                scale_path(2022) + f"[{i}].threshold": {"2022": float("inf")}
                for i in (1, 2)
            },
            0.0000,
        ),
    ],
)
def test_director_bands_leave_ordinary_employee_alone(reform, charge):
    # (30,000 - 11,908) * 12.73% unless below both limits.
    # Ordinary employee: (30,000 - 9,880) * 13.25%.
    sim = london(2022, reform, [director(30_000)], [{"employment_income": 30_000}])
    assert sim.calculate("ni_class_1_employee", 2022).tolist() == pytest.approx(
        [charge, 2665.9000], abs=0.001
    )


@pytest.mark.parametrize("year,threshold", [(2022, 11_908), (2023, 12_570)])
def test_annual_liability_on_even_pay(year, threshold):
    # SSCBA s. 6(1)(a): six liable paydays put pay exactly at the threshold.
    birthday = (year - 66) * 10_000 + 1006
    sim = london(
        year,
        {scale_path(year) + "[2].threshold": {str(year): 10_000}},
        [director(2 * threshold, age=66, date_of_birth=birthday)],
    )
    assert sim.calculate("ni_class_1_employee", year)[0] == 0.0000


@pytest.mark.parametrize("year", [2022, 2023])
def test_raised_primary_threshold(year):
    # No liability between the £50,270 upper limit and the new threshold.
    sim = london(
        year,
        {scale_path(year) + "[1].threshold": {str(year): 60_000}},
        [director(55_000)],
    )
    assert sim.calculate("ni_class_1_employee", year)[0] == 0.0000


def test_crossed_limit_changes_awards_and_class_4():
    sim = london(
        2022,
        {scale_path(2022) + "[2].threshold": {"2022": 10_000}},
        [director(30_000), {"age": 2}, {"age": 7}],
        [director(11_480), {}],
        [director(30_000, self_employment_income=60_000)],
        [director(94_870.79)],
    )
    # No main band. Above £11,908, charge 2.73% of pay over £10,000.
    assert sim.calculate("ni_class_1_employee", 2022)[[0, 3, 5, 6]].tolist() == (
        pytest.approx([546.0000, 0.0000, 546.0000, 2316.9726], abs=0.001)
    )
    # The parent loses 55% of £1,809.20, more than £928.34. For the
    # couple 55% of £11,480 exceeds £6,308.64. Neither retains qualifying UC.
    for variable in ("universal_credit", "cost_of_living_support_payment"):
        assert sim.calculate(variable, 2022)[:2].tolist() == [0.0000, 0.0000]
    # Reg 100 no longer restricts (50,270 - 11,908) * 9.73% + 9,730 * 2.73%.
    assert sim.calculate("ni_class_4", 2022)[5] == pytest.approx(3998.2516, abs=0.001)


def test_cap_with_crossed_limit():
    sim = london(
        2022,
        {
            scale_path(2022) + "[2].threshold": {"2022": 10_000},
            "gov.hmrc.national_insurance.salary_sacrifice_pension_cap": {"2022": 2000},
        },
        [director(11_908, pension_contributions_via_salary_sacrifice=3000)],
        [director(30_000, pension_contributions_via_salary_sacrifice=3000)],
    )
    # (pay * 0.9984 + 1,000 - 10,000) * 2.73%. Only the first director
    # falls below £11,908 without the £1,000 excess.
    assert sim.calculate("ni_class_1_employee", 2022).tolist() == pytest.approx(
        [78.8683, 571.9896], abs=0.001
    )
    assert sim.calculate("salary_sacrifice_pension_ni_employee", 2022).tolist() == (
        pytest.approx([78.8683, 27.3000], abs=0.001)
    )


def test_appended_rate_does_not_replace_the_additional_rate():
    # £38,362 * 12.73% + £69,730 * 2.73%, including the last £20,000.
    sim = london(2022, AppendBand, [director(120_000)])
    assert sim.calculate("ni_class_1_employee", 2022)[0] == pytest.approx(
        6787.1116, abs=0.001
    )


def test_a_band_added_inside_the_pay_is_charged():
    # £18,092 x 12.73% to £30,000, then £10,000 x 20%.
    sim = london(2022, appended_band(30_000, 0.2), [director(40_000)])
    assert sim.calculate("ni_class_1_employee", 2022)[0] == pytest.approx(
        4303.1116, abs=0.001
    )


class RemoveTopBand(Reform):
    def apply(self):
        directors = self.parameters.gov.hmrc.national_insurance.class_1.directors
        directors.full_year_category_a_2022_23.employee_scale.brackets.pop()


def test_a_schedule_without_its_top_band():
    # £48,092 x 12.73%.
    sim = london(2022, RemoveTopBand, [director(60_000)])
    assert sim.calculate("ni_class_1_employee", 2022)[0] == pytest.approx(
        6122.1116, abs=0.001
    )
    assert sim.calculate("esa_exempt_work_earnings", 2022)[0] > 0


def retired_top_band(replacement=None, threshold=None):
    """Take the threshold away, or keep one and take the rate away."""

    class RetireTopBand(Reform):
        def apply(self):
            directors = self.parameters.gov.hmrc.national_insurance.class_1.directors
            scale = directors.full_year_category_a_2022_23.employee_scale
            top = scale.brackets[-1]
            if replacement is not None:
                band = top.clone()
                band.parent = scale
                scale.brackets.append(band)
                band.threshold.update(period="year:2022:50", value=replacement)
            top.threshold.update(period="year:2022:50", value=threshold)
            if threshold is not None:
                top.rate.update(period="year:2022:50", value=None)

    return RetireTopBand


@pytest.mark.parametrize("replacement", [None, 45_000])
@pytest.mark.parametrize("threshold", [None, 10_000, 11_908, 50_270])
def test_a_top_band_without_a_threshold_or_rate(replacement, threshold):
    # (£31,000 - £11,908) x 12.73%, and £1,000 x 12.73% without the excess.
    sim = london(
        2022,
        retired_top_band(replacement, threshold),
        [director(30_000, salary_sacrifice_pension_ni_excess=1_000)],
    )
    assert sim.calculate("ni_class_1_employee", 2022)[0] == pytest.approx(
        2430.4116, abs=0.001
    )
    assert sim.calculate("salary_sacrifice_pension_ni_employee", 2022)[
        0
    ] == pytest.approx(127.3, abs=0.001)
    assert sim.calculate("esa_exempt_work_earnings", 2022)[0] > 0


def test_first_band_edit_outside_schedule_year():
    # (30,000 - 12,570) * 11.5%. A later edit cannot affect 2023.
    sim = london(
        2023,
        {scale_path(2023) + "[0].rate": {"2024": 0.05}},
        [director(30_000)],
    )
    assert sim.calculate("ni_class_1_employee", 2023)[0] == pytest.approx(
        2004.4500, abs=0.001
    )
