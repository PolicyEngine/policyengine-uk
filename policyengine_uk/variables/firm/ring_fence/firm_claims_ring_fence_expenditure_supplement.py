from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_claims_ring_fence_expenditure_supplement(Variable):
    value_type = bool
    entity = Firm
    label = "Firm claims ring fence expenditure supplement for the year"
    documentation = (
        "Whether the company claims post-commencement ring fence "
        "expenditure supplement for the year (section 321 of the "
        "Corporation Tax Act 2010). Supplement claimed for periods before "
        "the trade began is a deduction in the commencement period, so it "
        "belongs in firm_ring_fence_profits instead. Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/321",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/315",
    )
