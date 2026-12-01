from policyengine_uk.model_api import *


class married_couples_allowance_qualifying_months(Variable):
    value_type = int
    entity = Person
    label = "Qualifying tax months for Married Couple’s Allowance"
    documentation = (
        "Enter 12 for an eligible primary claim under ITA 2007 s. 45 or 46, "
        "or subtract the tax months ending before the wedding or formation "
        "of the civil partnership in the year to which s. 54 applies. Each "
        "tax month ends on the fifth. Supply the claim in each applicable "
        "tax year. A year without a supplied claim has zero qualifying months. "
        "The input identifies the claimant under the applicable marriage, "
        "income, birth-date and residence rules."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/54"

    def formula(person, period, parameters):
        return person.filled_array(0)
