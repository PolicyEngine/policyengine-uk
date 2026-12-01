import numpy as np
from numpy.testing import assert_allclose

from policyengine_uk import CountryTaxBenefitSystem
from policyengine_uk.utils.legacy_means_test_tax import main_band_class_4


def test_notional_class_4_prorates_both_limits_for_a_26_week_assessment():
    scale = (
        CountryTaxBenefitSystem()
        .parameters("2019")
        .gov.hmrc.national_insurance.class_4.contribution_scale
    )
    profit = np.array([4_000, 5_000, 26_000])
    deduction = main_band_class_4(profit, scale, assessment_year_fraction=0.5)
    assert_allclose(deduction, [0, 61.56, 1_861.56], atol=0.01)
    assert_allclose(deduction * 2, main_band_class_4(profit * 2, scale), atol=0.01)
