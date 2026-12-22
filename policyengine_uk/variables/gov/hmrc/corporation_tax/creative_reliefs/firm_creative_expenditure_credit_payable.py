from policyengine_uk.model_api import *
from policyengine_uk.utils.expenditure_credit import (
    expenditure_credit_after_notional_tax,
)


class firm_creative_expenditure_credit_payable(Variable):
    value_type = float
    entity = Firm
    label = "Firm Audio-Visual and Video Games Expenditure Credit paid out"
    documentation = (
        "The part of firm_creative_expenditure_credit paid to the firm (CTA "
        "2009 s.1179CC). Step 1 sets the credit against the year's "
        "corporation tax, after the R&D expenditure credit (no rule sets the "
        "order; this is a modelling choice). Step 2 caps what is left at the "
        "credit less corporation tax on it at the main rate, whatever the "
        "company's profits. The rest of the steps (other periods, group "
        "surrender, other HMRC debts) are taken to end in payment. The amount "
        "held back at step 2 carries forward (s.1179CD) and is not modelled. "
        "There is no cap by reference to PAYE and National Insurance."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1179CC",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1179CD",
    )

    def formula(firm, period, parameters):
        main_rate = parameters(period).gov.hmrc.corporation_tax.main_rate
        tax_left = max_(
            firm("corporation_tax_before_credits", period)
            - firm("firm_community_investment_tax_relief", period)
            - firm("firm_double_taxation_relief", period)
            - firm("firm_rd_expenditure_credit", period),
            0,
        )
        credit = firm("firm_creative_expenditure_credit", period)
        return expenditure_credit_after_notional_tax(credit, tax_left, main_rate)
