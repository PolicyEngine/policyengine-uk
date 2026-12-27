from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_margin_scheme_sales(Variable):
    label = "Sales under the VAT margin scheme for second-hand goods"
    documentation = (
        "The selling prices, which include any VAT, of second-hand goods, "
        "works of art, antiques and collectors' items the firm sold in the "
        "year under the margin scheme (VATA 1994 s.50A; VAT (Special "
        "Provisions) Order 1995 art 12), at the standard rate. VAT is due "
        "on the margin only (firm_margin_scheme_vat). The margin on an item "
        "is the excess of its selling price over its purchase price (s.50A(4)), "
        "so an item sold at a loss bears no VAT and its loss does not reduce "
        "the VAT on other items: leave items sold at or below cost out of "
        "this input and out of firm_margin_scheme_purchases. A dealer using "
        "global accounting enters the year's totals; a negative total margin "
        "carried into the next year is not modelled. Supply these sales "
        "apart from firm_standard_rated_supplies, not as part of them. "
        "The full selling price counts towards the VAT registration test "
        "(firm_vat_registration_turnover), but these sales are left out of "
        "the partial exemption proportion. A firm with margin scheme sales "
        "cannot use the flat rate scheme. Goods at the reduced rate (a 1/21 "
        "VAT fraction) are not modelled. Defaults to 0; negative values are "
        "read as 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/50A",
        "https://www.legislation.gov.uk/uksi/1995/1268/article/12",
        "https://www.gov.uk/guidance/how-to-work-out-the-margin-and-vat-due-using-vat-margin-schemes",
    )
