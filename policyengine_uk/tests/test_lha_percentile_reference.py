"""Check that the model exposes the source for the LHA percentile."""

from policyengine_uk import CountryTaxBenefitSystem


def test_lha_percentile_cites_both_great_britain_resets():
    system = CountryTaxBenefitSystem()
    assert system.parameters("2026-04-01").gov.dwp.LHA.percentile == 0.30
    references = system.parameters.gov.dwp.LHA.percentile.metadata["reference"]
    assert {reference["href"] for reference in references} == {
        "https://www.legislation.gov.uk/uksi/2020/371/regulation/4/made",
        "https://www.legislation.gov.uk/uksi/2024/11/made",
    }
