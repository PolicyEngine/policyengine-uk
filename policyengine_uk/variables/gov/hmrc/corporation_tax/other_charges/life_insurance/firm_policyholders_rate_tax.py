from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_policyholders_rate_tax(Variable):
    value_type = float
    entity = Firm
    label = "Firm corporation tax at the policyholders' rate"
    documentation = (
        "Corporation tax on the policyholders' share of an insurance "
        "company's I minus E profit at the policyholders' rate (Finance Act "
        "2012 section 102). "
        "The rate is the basic rate of income tax for the tax year "
        "beginning in the financial year up to 2026-27, and the savings "
        "basic rate from 2027-28 (section 102(3) as amended by Finance Act "
        "2026 Schedule 1 paragraph 54). The model reads its savings basic "
        "rate parameter, which equals the basic rate of 20% before 2027-28. "
        "For 2027-28 Finance Act 2026 section 5 sets the savings basic rate "
        "at 22%; the parameter holds 24%, which adds the further 2 points "
        "announced at Budget 2026 and not yet enacted. The share is outside "
        "the "
        "supplied profits, and outside augmented profits for the small "
        "profits rate (section 102(5))."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2012/14/section/102",
        "https://www.legislation.gov.uk/ukpga/2012/14/section/102/enacted",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.hmrc.income_tax.rates.savings.basic
        share = firm("firm_policyholders_share_of_i_minus_e_profit", period)
        return rate * share
