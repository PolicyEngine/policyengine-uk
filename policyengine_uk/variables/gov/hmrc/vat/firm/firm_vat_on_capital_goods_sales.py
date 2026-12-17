from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_vat_on_capital_goods_sales(Variable):
    label = "VAT on sales of capital goods whose input VAT was claimed under the flat rate scheme"
    documentation = (
        "VAT at the standard rate on firm_flat_rate_capital_goods_sales "
        "(negative values read as 0). It is added to the firm's liability "
        "under the flat rate scheme, where the sale is not a relevant supply "
        "(reg 55C(4)), and under normal accounting. It is kept out of output "
        "VAT, because the sale of a capital asset is left out of the "
        "registration test (VATA 1994 Sch 1 para 1(7)), the flat rate "
        "joining test (reg 55L(2)(a)) and the partial exemption proportion "
        "(reg 101(3)(a))."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55C",
        "https://www.legislation.gov.uk/ukpga/1994/23/schedule/1/paragraph/1",
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55L",
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/101",
    )

    def formula(firm, period, parameters):
        sales = max_(firm("firm_flat_rate_capital_goods_sales", period), 0)
        return sales * parameters(period).gov.hmrc.vat.standard_rate
