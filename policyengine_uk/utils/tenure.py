"""Tenure categories shared by household and benefit-unit rental flags."""


def is_renting_tenure(tenure):
    tenures = tenure.possible_values
    return (
        (tenure == tenures.RENT_PRIVATELY)
        | (tenure == tenures.RENT_FROM_COUNCIL)
        | (tenure == tenures.RENT_FROM_HA)
    )


def owes_site_payment(benunit, period):
    """Families that owe a qualifying site or mooring payment for a home that
    isn't rented. A renter's payment for the site is part of the rent."""
    tenure = benunit.household("tenure_type", period)
    return benunit(
        "has_qualifying_site_or_mooring_liability", period
    ) & ~is_renting_tenure(tenure)
