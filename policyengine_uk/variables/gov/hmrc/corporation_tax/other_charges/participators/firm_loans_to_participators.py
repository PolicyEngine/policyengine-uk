from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_loans_to_participators(Variable):
    value_type = float
    entity = Firm
    label = "Firm loans to participators outstanding at the due date"
    documentation = (
        "Loans and advances made in the accounting period by a close "
        "company to a participator or an associate of one (including debts "
        "treated as loans by section 455(4)), that are still outstanding on"
        " the day the section 455 tax falls due, 9 months and 1 day after "
        "the end of the period. Leave out amounts repaid, released or "
        "written off before that day: section 458 relief then cancels the "
        "tax before it is due. Leave out loans excepted by section 456. "
        "Leave 0 for a company that is not a close company. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/455",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/458",
    )
