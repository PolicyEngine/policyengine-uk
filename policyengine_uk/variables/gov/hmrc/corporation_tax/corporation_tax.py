from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class corporation_tax(Variable):
    value_type = float
    entity = Firm
    label = "Corporation tax"
    documentation = (
        "Corporation tax after setting the R&D expenditure credit, and then "
        "the Audio-Visual and Video Games Expenditure Credits, against it. "
        "The parts of the credits paid out, after the notional tax deduction, "
        "are firm_rdec_excess_payable and "
        "firm_creative_expenditure_credit_payable. "
        "The bank surcharge and the supplementary charge on ring fence "
        "profits are separate variables."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = "https://www.legislation.gov.uk/ukpga/2009/4/section/1042I"

    def formula(firm, period, parameters):
        tax = firm("corporation_tax_before_credits", period)
        credit = firm("firm_rd_expenditure_credit", period)
        creative = firm("firm_creative_expenditure_credit", period)
        return max_(tax - credit - creative, 0)
