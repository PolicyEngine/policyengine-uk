from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_flat_rate_expected_income_next_year(Variable):
    label = (
        "Expected income including VAT in the next year, for the VAT flat rate scheme"
    )
    documentation = (
        "The total value of the firm's income including VAT that HMRC is "
        "satisfied it will have in the next year. A continuing member of the "
        "flat rate scheme over the £230,000 leaving limit stays in if this is "
        "at most £191,500 (reg 55M(2)). Supplying a value assumes HMRC is "
        "satisfied. Used only where supplied, or where a reform gives it "
        "another formula; otherwise it reports this year's flat rate "
        "turnover (firm_flat_rate_turnover) and no firm stays in this way. "
        "Neutralised, it is never used. A value applies to its own year "
        "only; it is not carried to later years."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55M"

    def formula(firm, period, parameters):
        return firm("firm_flat_rate_turnover", period)
