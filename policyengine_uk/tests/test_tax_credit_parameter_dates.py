from policyengine_uk import CountryTaxBenefitSystem


def test_tax_credit_awards_close_on_6_april_2025():
    parameters = CountryTaxBenefitSystem().parameters
    # SI 2019/167 article 3(10) ends the saving for ongoing awards.
    assert parameters("2025-04-05").gov.dwp.tax_credits.active is True
    assert parameters("2025-04-06").gov.dwp.tax_credits.active is False


def test_final_rates_start_on_6_april_2024():
    parameters = CountryTaxBenefitSystem().parameters

    def rates(date):
        tax_credits = parameters(date).gov.dwp.tax_credits
        elements = tax_credits.child_tax_credit.elements
        return (
            elements.child_element,
            elements.dis_child_element,
            elements.severe_dis_child_element,
            tax_credits.means_test.income_threshold_CTC_only,
        )

    # SI 2023/237 and SI 2024/247 set the annual amounts.
    assert rates("2024-04-05") == (3235, 3905, 5480 - 3905, 18725)
    assert rates("2024-04-06") == (3455, 4170, 5850 - 4170, 19995)


def test_working_tax_credit_taper_threshold_changes_on_16_april_2024():
    threshold = CountryTaxBenefitSystem().parameters.gov.dwp.tax_credits.means_test
    # SI 2024/510 corrects the amount in regulation 7(3), Step 4.
    assert threshold.income_threshold("2024-04-06") == 7995
    assert threshold.income_threshold("2024-04-15") == 7995
    assert threshold.income_threshold("2024-04-16") == 7955


def test_final_rates_stay_available_without_uprating_after_closure():
    parameters = CountryTaxBenefitSystem().parameters
    # HMRC publishes no rates for the tax year beginning on 6 April 2025.
    for date in ("2025-04-05", "2025-04-06", "2026-04-06", "2027-04-06"):
        tax_credits = parameters(date).gov.dwp.tax_credits
        elements = tax_credits.child_tax_credit.elements
        assert elements.child_element == 3455
        assert elements.dis_child_element == 4170
        assert elements.severe_dis_child_element == 1680
        assert tax_credits.means_test.income_threshold == 7955
        assert tax_credits.means_test.income_threshold_CTC_only == 19995


def test_step_one_disregard_starts_with_tax_credit_awards():
    disregard = CountryTaxBenefitSystem().parameters.gov.dwp.tax_credits.means_test
    # SI 2002/2006 regulations 1 and 3 start the £300 disregard in 2003 to 2004.
    assert disregard.non_earned_disregard("2003-04-05") is None
    assert disregard.non_earned_disregard("2003-04-06") == 300


def test_tax_credit_payment_minimum_starts_with_awards():
    minimum = CountryTaxBenefitSystem().parameters.gov.dwp.tax_credits.min_benefit
    # SI 2002/2008 regulations 1 and 9 apply the £26 floor from 2003 to 2004.
    assert minimum("2003-04-05") is None
    assert minimum("2003-04-06") == 26
