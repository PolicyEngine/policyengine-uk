from policyengine_uk.model_api import *


class firm_cir_net_tax_interest_expense(Variable):
    value_type = float
    entity = Firm
    label = "Firm net tax-interest expense for the corporate interest restriction"
    documentation = (
        "The firm's (standing for its worldwide group's) aggregate net "
        "tax-interest expense for the year: the net tax-interest expense of its "
        "companies less their net tax-interest income, under section 390 of "
        "TIOPA 2010. Negative where the group has net tax-interest income, "
        "which section 396 adds to the interest allowance. Amount supplied. "
        "Where firm_profit_before_interest_restriction is false (the default), "
        "the supplied profit is the tax-return figure and has already deducted "
        "this expense less any disallowance; the model adds back only a change "
        "in the disallowance. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2010/8/section/390"
