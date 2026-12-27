from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class landfill_tax(Variable):
    value_type = float
    entity = Firm
    label = "Landfill tax"
    documentation = (
        "UK landfill tax on the firm's taxable disposals, for which the site "
        "operator is liable (Finance Act 1996 s.41): the standard rate per "
        "tonne, and the lower rate per tonne of qualifying material and "
        "qualifying fines (s.42). It is charged in England and Northern "
        "Ireland (s.40(1)): from firm_region, a firm in Scotland pays none "
        "from 1 April 2015 and one in Wales none from 1 April 2018. "
        "Scottish landfill tax (scottish_landfill_tax) and Welsh landfill "
        "disposals tax (landfill_disposals_tax) replace it there. Rates are "
        "read at 30 April, so the rates from 1 April apply to the whole "
        "year. Not modelled: the "
        "exemptions, the landfill communities fund credit, bad debt relief "
        "and the tax on disposals outside a permitted site."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/8/section/40",
        "https://www.legislation.gov.uk/ukpga/1996/8/section/41",
        "https://www.legislation.gov.uk/ukpga/1996/8/section/42",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.landfill_tax
        region = firm("firm_region", period)
        regions = region.possible_values
        excluded = ((region == regions.SCOTLAND) & (not p.charged_in.scotland)) | (
            (region == regions.WALES) & (not p.charged_in.wales)
        )
        standard = max_(firm("firm_landfill_tonnes_standard_rate", period), 0)
        lower = max_(firm("firm_landfill_tonnes_lower_rate", period), 0)
        tax = standard * p.rate.standard + lower * p.rate.lower
        return where(excluded, 0, tax)
