from policyengine_uk import CountryTaxBenefitSystem


def test_tax_credit_awards_close_on_6_april_2025():
    parameters = CountryTaxBenefitSystem().parameters
    # SI 2019/167 article 3(10) ends the saving for ongoing awards.
    assert parameters("2025-04-05").gov.dwp.tax_credits.active is True
    assert parameters("2025-04-06").gov.dwp.tax_credits.active is False
