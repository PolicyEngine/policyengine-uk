from policyengine_uk.model_api import *


class uc_eligible_rent(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Eligible rent for Universal Credit before caps and deductions"
    documentation = (
        "The rent remaining after the model applies the liability and occupation "
        "inputs to ordinary rent and to each person's board or lodging rent. "
        "The benefit unit's rent-liability flag defaults to positive rent. For a "
        "shared social tenancy the model applies the listed-payer share to the "
        "whole household rent when supplied. If callers supply only benefit-unit "
        "rent, the model treats the ordinary rent in it as already apportioned."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/26",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        rent = benunit("benunit_rent", period)
        paid_to_householder = add(
            person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"]
        )
        lodging_qualifies = person(
            "uc_occupies_board_or_lodging_accommodation", period
        ) & (~person("uc_board_or_lodging_payee_is_excluded_relative", period))
        # The aggregate rent already includes board and lodging. Remove that
        # component before qualifying its payments and cap it at the amount
        # included in the aggregate if an input supplies a lower total.
        ordinary_rent = max_(rent - benunit.sum(paid_to_householder), 0)
        lodging_rent = min_(rent, benunit.sum(paid_to_householder * lodging_qualifies))
        tenure = benunit("benunit_tenure_type", period)
        social = (tenure == tenure.possible_values.RENT_FROM_COUNCIL) | (
            tenure == tenure.possible_values.RENT_FROM_HA
        )
        whole_rent = benunit.value_from_first_person(person.household("rent", period))
        listed_share = benunit("uc_social_rent_listed_payer_share", period)
        ordinary_rent = where(
            social & (listed_share < 1) & (whole_rent > 0),
            whole_rent * listed_share,
            ordinary_rent,
        )
        occupied = benunit("uc_occupies_rented_accommodation", period)
        liable = benunit("benunit_is_rent_liable", period)
        excluded = benunit("in_specified_or_temporary_accommodation", period)
        return where(
            liable & ~excluded, where(occupied, ordinary_rent, 0) + lodging_rent, 0
        )
