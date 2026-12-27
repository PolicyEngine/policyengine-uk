from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import bill_left_before, characteristics


class firm_ni_hardship_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland hardship rates relief of the firm"
    documentation = (
        "Hardship relief in Northern Ireland: the Department of Finance may "
        "reduce or repay rates in whole or part where there are exceptional "
        "circumstances and the ratepayer would otherwise suffer hardship "
        "(Non-Domestic Rating (Hardship Relief) Regulations (Northern "
        "Ireland) 2007). The Department decides the amount, so the firm "
        "supplies the share granted (firm_ni_hardship_rates_relief_share); "
        "the model applies it to the bill left after the other reliefs. It "
        "is an amount supplied, not a computed rule."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/nisr/2007/20/made"

    def formula(firm, period, parameters):
        facts = characteristics(firm, period)
        share = np.clip(firm("firm_ni_hardship_rates_relief_share", period), 0, 1)
        bill = bill_left_before(firm, period, "firm_ni_hardship_rates_relief")
        return where(facts.northern_ireland, bill * share, 0)
