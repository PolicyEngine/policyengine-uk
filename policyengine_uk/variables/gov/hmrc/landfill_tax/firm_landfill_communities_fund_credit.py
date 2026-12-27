from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_landfill_communities_fund_credit(Variable):
    value_type = float
    entity = Firm
    label = "Landfill communities fund credit"
    documentation = (
        "Credit against UK landfill tax for qualifying contributions to "
        "approved environmental bodies (The Landfill Tax Regulations 1996 "
        "reg.31): 90% of firm_landfill_communities_fund_contributions "
        "(reg.31(2)), up to the cap, a share of the tax before the credit "
        "(firm_landfill_tax_before_credit; reg.31(3), (7), (10)): 5.3% from "
        "1 April 2017 and 8.3% from 1 April 2027, announced and not yet law. "
        "It comes off landfill_tax. A firm in Scotland or Wales, which pays "
        "no UK landfill tax, gets none. The model applies the cap to the "
        "fiscal year's tax, read at 30 April, as if it were the contribution "
        "year from 1 April, and gives the credit in the year of the "
        "contribution, not for an earlier accounting period under reg.31(2). "
        "Not modelled: years before 2017-18 (0), the first contribution year "
        "of a new registration, the 10% the operator or a contributing third "
        "party must make up, and the repayment of credit when a body spends "
        "the money on unapproved objects. A relief, not support. Negative "
        "contributions count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1996/1527/regulation/31",
        "https://www.gov.uk/government/publications/landfill-communities-fund-value-for-2027-to-2028/landfill-communities-fund-value-2027-to-2028",
    )

    def formula_2017(firm, period, parameters):
        p = parameters(period).gov.hmrc.landfill_tax.communities_fund
        contributions = max_(
            firm("firm_landfill_communities_fund_contributions", period), 0
        )
        cap = firm("firm_landfill_tax_before_credit", period) * p.cap
        return min_(contributions * p.credit_rate, cap)
