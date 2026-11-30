import pytest

from policyengine_uk import CountryTaxBenefitSystem


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize(
    "date, standard, benefits, first_stage, second_stage, over_60",
    [
        (
            "2025-07-31",
            (8_610, 10_227, 13_348),
            (10_158, 11_658, 14_557),
            (4.323, 4.42, 4.624),
            (6.91, 6.84, 6.73),
            (4_327, 4.40),
        ),
        (
            "2025-08-01",
            (8_877, 10_544, 13_762),
            (10_473, 12_019, 15_008),
            (4.196, 4.289, 4.487),
            (6.71, 6.64, 6.53),
            (4_461, 4.27),
        ),
        (
            "2026-07-31",
            (8_877, 10_544, 13_762),
            (10_473, 12_019, 15_008),
            (4.196, 4.289, 4.487),
            (6.71, 6.64, 6.53),
            (4_461, 4.27),
        ),
        (
            "2026-08-01",
            (9_118, 10_830, 14_135),
            (10_757, 12_345, 15_415),
            (4.088, 4.179, 4.37),
            (6.54, 6.47, 6.36),
            (4_582, 4.16),
        ),
    ],
)
def test_maintenance_loan_rates_change_in_august(
    date, standard, benefits, first_stage, second_stage, over_60
):
    # Regulations 80A to 80C give the rates for each academic year.
    p = CountryTaxBenefitSystem().parameters(date).gov.dfe.maintenance_loans
    living_arrangements = (
        "living_with_parents",
        "away_outside_london",
        "away_in_london",
    )
    for schedule, amounts in (
        (p.full_time.maximum, standard),
        (p.full_time.maximum_entitled_to_benefits, benefits),
        (p.full_time.taper.entitled_to_benefits.first_stage, first_stage),
        (p.full_time.taper.entitled_to_benefits.second_stage, second_stage),
        (p.full_time.taper.not_entitled, second_stage),
    ):
        assert (
            tuple(getattr(schedule, place) for place in living_arrangements) == amounts
        )
    assert (p.over_60.max_amount, p.over_60.reduction_per_pound) == over_60


@pytest.mark.parametrize(
    "date, adult_grant, parents_allowance, disability_maximum",
    [
        ("2025-07-31", (3_438, 15_621.98), (1_963, 18_835.98), 26_948),
        ("2025-08-01", (3_545, 15_835.98), (2_024, 18_957.98), 27_783),
        ("2026-08-01", (3_545, 15_835.98), (2_024, 18_957.98), 27_783),
    ],
)
def test_2025_grant_rates_apply_from_august_and_stay_frozen(
    date, adult_grant, parents_allowance, disability_maximum
):
    # Regulations 41, 44, 46 and 47 give the rates and ceilings.
    p = CountryTaxBenefitSystem().parameters(date).gov.dfe
    assert (
        p.adult_dependants_grant.maximum,
        p.adult_dependants_grant.income_limit,
    ) == (adult_grant)
    assert (
        p.parents_learning_allowance.maximum,
        p.parents_learning_allowance.income_limit,
    ) == parents_allowance
    assert p.disabled_students_allowance.maximum == disability_maximum
