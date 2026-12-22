from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class corporation_tax(Variable):
    value_type = float
    entity = Firm
    label = "Corporation tax"
    documentation = (
        "Corporation tax chargeable less community investment tax relief "
        "and then double taxation relief (CT600 boxes 445 and 450), less "
        "the R&D expenditure credit and then the Audio-Visual and Video "
        "Games Expenditure Credits set against what is left. "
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
        # CITR, then double taxation relief, reduce the tax chargeable
        # (CT600 boxes 445 and 450); the expenditure credits come after.
        reliefs = firm("firm_community_investment_tax_relief", period) + firm(
            "firm_double_taxation_relief", period
        )
        credit = firm("firm_rd_expenditure_credit", period)
        creative = firm("firm_creative_expenditure_credit", period)
        return max_(tax - reliefs - credit - creative, 0)
