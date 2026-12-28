from policyengine_uk.model_api import *


class firm_petroleum_revenue_tax_carry_back_repayment(Variable):
    value_type = float
    entity = Firm
    label = "Firm petroleum revenue tax repaid from carrying back a field loss"
    documentation = (
        "Amount supplied: petroleum revenue tax of earlier chargeable periods "
        "repaid to the firm in the year because an allowable loss of an oil "
        "field, often from decommissioning, is set against the field's "
        "profits of earlier periods (Oil Taxation Act 1975 section 7(2) and "
        "(3)). The rate has been 0% for chargeable periods ending after 31 "
        "December 2015, but a loss carried back to earlier periods repays tax "
        "at the rates of those periods. The model holds no field profits, so "
        "no rule is applied. Leave out interest on the repayment, and any "
        "repayment of corporation tax or supplementary charge, which goes in "
        "firm_ring_fence_decommissioning_carry_back_repayment. The repayment "
        "is also income for corporation tax in the accounting period in which "
        "the field loss arose (Corporation Tax Act 2010 section 301), which "
        "may not be the year it is paid: include it in "
        "firm_ring_fence_profits for that period, since the model does not "
        "add it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/1975/22/section/7",
        "https://www.legislation.gov.uk/ukpga/1975/22/schedule/2/paragraph/17",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/301",
        "https://www.legislation.gov.uk/ukpga/2016/24/section/140",
    )
