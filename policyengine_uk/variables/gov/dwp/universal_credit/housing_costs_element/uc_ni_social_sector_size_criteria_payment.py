from policyengine_uk.model_api import *


class uc_ni_social_sector_size_criteria_payment(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Northern Ireland Universal Credit social sector size criteria supplementary payment"
    documentation = (
        "The annual equivalent of Northern Ireland’s statutory welfare "
        "supplementary payment for Universal Credit recipients with a "
        "social rent under-occupancy deduction. The model adds the payment "
        "to household benefits and government spending. It assesses Universal "
        "Credit and other social security entitlements separately. These "
        "regulations commenced on 20 March 2025."
    )
    reference = (
        "https://www.legislation.gov.uk/nisi/2015/2006/article/137A",
        "https://www.legislation.gov.uk/nisr/2025/58/regulation/1/made",
        "https://www.legislation.gov.uk/nisr/2025/58/regulation/4/made",
        "https://www.legislation.gov.uk/nisr/2025/58/regulation/5/made",
        "https://www.legislation.gov.uk/nisr/2025/58/regulation/11/made",
        "https://www.legislation.gov.uk/nisr/2025/58/regulation/13/made",
        "https://www.legislation.gov.uk/nisr/2025/58/regulation/14/made",
    )

    def formula_2025(benunit, period, parameters):
        country = benunit.value_from_first_person(
            benunit.members.household("country", period)
        )
        in_ni = country == country.possible_values.NORTHERN_IRELAND
        housing = benunit("uc_housing_costs_element", period)
        award = benunit("universal_credit", period) + benunit("uc_deductions", period)
        deduction = benunit("uc_social_rent_under_occupancy_deduction", period)
        # With a positive housing element, article 137A(6) caps the payment
        # at the amount by which the deduction reduces that element.
        return where(in_ni & (housing > 0) & (award > 0), deduction, 0)
