from policyengine_uk.system import system


def test_the_welsh_offer_starts_nationwide_in_april_2019():
    assert not system.parameters(
        "2019-03-31"
    ).gov.welsh_government.childcare_offer.in_effect
    assert system.parameters(
        "2019-04-01"
    ).gov.welsh_government.childcare_offer.in_effect
