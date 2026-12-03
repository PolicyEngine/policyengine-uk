from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.uc_social_rent_listed_payer_share import (
    is_social_rent,
    social_rent_payers,
)


class uc_eligible_rent(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Eligible rent for Universal Credit before caps and deductions"
    documentation = (
        "The rent remaining after applying the liability, occupation and "
        "excluded-payee inputs to ordinary rent and to each person’s board or "
        "lodging rent. For shared social rent it applies the listed-payer "
        "fraction within the unit to that unit’s qualifying ordinary rent. "
        "Supply uc_social_rent_adjudicated_share when a determination already "
        "sets the amount attributable to listed payers."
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
        # If an input supplies a lower aggregate, cap the eligible board and
        # lodging payments at the amount included in that aggregate.
        lodging_rent = min_(rent, benunit.sum(paid_to_householder * lodging_qualifies))
        ordinary_rent = benunit("uc_qualifying_ordinary_rent", period)
        liable, listed = social_rent_payers(person, period)
        unit_payers = benunit.sum(liable)
        listed_share = where(
            unit_payers > 0, benunit.sum(listed) / max_(unit_payers, 1), 1
        )
        adjudicated = benunit("uc_social_rent_adjudicated_share", period)
        social_rent = is_social_rent(benunit("benunit_tenure_type", period))
        ordinary_rent = where(
            social_rent & (ordinary_rent > 0) & (adjudicated >= 0),
            adjudicated,
            ordinary_rent * listed_share,
        )
        liable = benunit("benunit_is_rent_liable", period)
        excluded = benunit("in_specified_or_temporary_accommodation", period)
        return ordinary_rent + where(liable & ~excluded, lodging_rent, 0)
