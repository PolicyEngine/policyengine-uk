from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_loans_to_participators_relief(Variable):
    value_type = float
    entity = Firm
    label = "Firm relief for repaid loans to participators"
    documentation = (
        "Amount supplied: section 458 relief due to the company in the "
        "year, in pounds of tax, for loans to participators charged under "
        "section 455 in an earlier period that were repaid, released or "
        "written off on or after the day the tax fell due. The relief is "
        "the tax charged on the loan at the rate for the tax year the loan "
        "was made, or a proportionate part of it, and is not given until 9 "
        "months after the end of the accounting period of the repayment. "
        "The model applies no rule to this figure. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/section/458"
