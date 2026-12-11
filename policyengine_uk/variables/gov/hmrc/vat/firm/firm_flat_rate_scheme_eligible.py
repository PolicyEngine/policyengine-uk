from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.flat_rate_scheme import meets_flat_rate_scheme_limits


class firm_flat_rate_scheme_eligible(Variable):
    label = "Eligible for the VAT flat rate scheme"
    documentation = (
        "Whether the firm is within the flat rate scheme's turnover limits. A "
        "firm joining in the year needs taxable turnover, excluding VAT, of "
        "at most £150,000 (reg 55L). A continuing member "
        "(firm_flat_rate_scheme_continuing_member) stays until its total "
        "income including VAT is over £230,000 (reg 55M(1)(a)). Both tests "
        "use the year's turnover. Not modelled: the test on turnover "
        "expected in the next 30 days, leaving part-way through the year, "
        "and staying in after an exceptional year when next year's income is "
        "expected to be at most £191,500 (reg 55M(2))."
    )
    entity = Firm
    definition_period = YEAR
    value_type = bool
    reference = [
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55L",
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55M",
    ]

    def formula(firm, period, parameters):
        return meets_flat_rate_scheme_limits(
            firm,
            period,
            parameters(period),
            firm("firm_flat_rate_turnover", period),
        )
