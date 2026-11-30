from policyengine_uk.system import system


def test_welsh_childcare_offer_covers_parents_in_education_from_september_2022():
    assert not system.parameters(
        "2022-08-31"
    ).gov.welsh_government.childcare_offer.education_stages
    assert list(
        system.parameters(
            "2022-09-01"
        ).gov.welsh_government.childcare_offer.education_stages
    ) == ["UPPER_SECONDARY", "POST_SECONDARY", "TERTIARY"]
