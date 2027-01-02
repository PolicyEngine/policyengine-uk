from policyengine_uk.model_api import is_in, where
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.tenure import owes_site_payment
from policyengine_uk.variables.household.income._householder_rent import (
    only_landlord_rent_remains,
    uc_disallowed_householder_rent,
)


def is_uc_social_rent(benunit, period, tenure_type):
    tenure_types = tenure_type.possible_values
    # UC Sch 2 para 5 can also bar lodging because of a child's
    # relationship to a non-parent. Only the joint tenancy remains for UC,
    # even if HB still recognises the private agreement.
    landlord_only = only_landlord_rent_remains(
        benunit, period, uc_disallowed_householder_rent(benunit.members, period)
    )
    household_tenure = benunit.household("tenure_type", period)
    social = (tenure_types.RENT_FROM_COUNCIL, tenure_types.RENT_FROM_HA)
    social_rent = where(
        landlord_only, is_in(household_tenure, *social), is_in(tenure_type, *social)
    )
    # Sch 4 para 30 covers any rent payment to a provider of social housing.
    return social_rent | (
        owes_site_payment(benunit, period)
        & benunit("qualifying_site_or_mooring_provider_is_social", period)
    )


def claims_fit_bill(total, bill):
    """Apply paragraph 34(5) only when the combined claims exceed the bill."""
    return whole_pence(total) <= whole_pence(bill)
