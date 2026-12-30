from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks


class has_assessed_esa_contrib_award(Variable):
    value_type = bool
    entity = Person
    label = "entitled to contributory ESA worked out from entered facts"
    documentation = (
        "Whether the person has weeks of a contributory Employment and "
        "Support Allowance award worked out from entered facts "
        "(esa_contrib_calculated). A pension can reduce the payment to nil. "
        "The person is still entitled to the allowance, still has limited "
        "capability for work and still gets National Insurance credits for it."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/5/section/1",
        "https://www.legislation.gov.uk/ukpga/2007/5/section/2",
        "https://www.legislation.gov.uk/uksi/1975/556/regulation/8B",
    )

    def formula(person, period, parameters):
        return sum(assessed_award_weeks(person, period)) > 0
