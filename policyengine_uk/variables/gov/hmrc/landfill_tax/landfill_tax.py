from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class landfill_tax(Variable):
    value_type = float
    entity = Firm
    label = "Landfill tax"
    documentation = (
        "UK landfill tax on the firm's taxable disposals, for which the site "
        "operator is liable (Finance Act 1996 s.41): the tax before credit "
        "(firm_landfill_tax_before_credit: the standard rate per tonne, and "
        "the lower rate per tonne of qualifying material and qualifying fines, "
        "s.42) less the landfill communities fund credit "
        "(firm_landfill_communities_fund_credit). It is charged in England and "
        "Northern Ireland (s.40(1)): from firm_region, a firm in Scotland pays "
        "none from 1 April 2015 and one in Wales none from 1 April 2018. "
        "Scottish landfill tax (scottish_landfill_tax) and Welsh landfill "
        "disposals tax (landfill_disposals_tax) replace it there. Rates are "
        "read at 30 April, so the rates from 1 April apply to the whole "
        "year. With firm_landfill_communities_fund_contributions at its "
        "default, 0, there is no credit. Not modelled: the exemptions (the "
        "tonnes inputs are taxable disposals only), bad debt relief and the "
        "tax on disposals outside a permitted site."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/8/section/40",
        "https://www.legislation.gov.uk/ukpga/1996/8/section/41",
        "https://www.legislation.gov.uk/ukpga/1996/8/section/42",
        "https://www.legislation.gov.uk/uksi/1996/1527/regulation/31",
    )

    def formula(firm, period, parameters):
        tax = firm("firm_landfill_tax_before_credit", period)
        credit = firm("firm_landfill_communities_fund_credit", period)
        return max_(tax - credit, 0)
