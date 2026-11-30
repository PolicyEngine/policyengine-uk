from policyengine_uk import CountryTaxBenefitSystem


def test_work_allowances_change_for_assessment_periods_from_6_april_2026():
    timelines = CountryTaxBenefitSystem().projected_timelines
    prefix = "gov.dwp.universal_credit.means_test.work_allowance."

    # The 2026 Up-rating Order replaces £411 and £684 with £427 and £710.
    # Articles 1(3)(n) and 32 apply the new rates from 6 April.
    for name, old, new in [
        ("with_housing", 411, 427),
        ("without_housing", 684, 710),
    ]:
        timeline = timelines[prefix + name]
        on_5_april = next(
            entry.value for entry in timeline if entry.instant_str <= "2026-04-05"
        )
        on_6_april = next(
            entry.value for entry in timeline if entry.instant_str <= "2026-04-06"
        )
        assert (on_5_april, on_6_april) == (old, new)
