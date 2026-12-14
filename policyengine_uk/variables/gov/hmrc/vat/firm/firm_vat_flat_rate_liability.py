from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.flat_rate_scheme import flat_rate_liability


class firm_vat_flat_rate_liability(Variable):
    label = "VAT liability under the flat rate scheme"
    documentation = (
        "Flat rate percentage times VAT-inclusive flat rate turnover, less "
        "input VAT on capital goods over £2,000 claimed outside the flat "
        "rate (firm_flat_rate_capital_goods_input_vat, reg 55E). Other input "
        "VAT is not recovered. It can be negative, a repayment. Not "
        "modelled: output VAT at the normal rate on a later sale of those "
        "goods (reg 55C(4)), the deemed supply on leaving the scheme (reg "
        "55R) and the capital asset sales left out of the leaving test (reg "
        "55M(3))."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55K",
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55E",
    )

    def formula(firm, period, parameters):
        return flat_rate_liability(
            firm,
            period,
            firm("firm_flat_rate_percentage", period),
            firm("firm_flat_rate_turnover", period),
        )
