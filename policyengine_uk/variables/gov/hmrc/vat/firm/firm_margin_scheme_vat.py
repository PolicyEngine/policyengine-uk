from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_margin_scheme_vat(Variable):
    label = "VAT on sales under the margin scheme for second-hand goods"
    documentation = (
        "The VAT fraction of the standard rate (1/6 at 20%) times the "
        "margin: firm_margin_scheme_sales less firm_margin_scheme_purchases, "
        "floored at 0 (VATA 1994 s.50A(1) and (4)). It is part of the "
        "liability under normal accounting (firm_vat_normal_liability) and "
        "is kept out of firm_output_vat. With both inputs at their default "
        "of 0 it is 0."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/50A",
        "https://www.gov.uk/guidance/how-to-work-out-the-margin-and-vat-due-using-vat-margin-schemes",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.hmrc.vat.standard_rate
        sales = max_(firm("firm_margin_scheme_sales", period), 0)
        purchases = max_(firm("firm_margin_scheme_purchases", period), 0)
        margin = max_(sales - purchases, 0)
        return margin * rate / (1 + rate)
