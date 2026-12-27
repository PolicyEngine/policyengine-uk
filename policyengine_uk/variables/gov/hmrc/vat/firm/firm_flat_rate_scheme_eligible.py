from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.flat_rate_scheme import meets_flat_rate_scheme_limits


class firm_flat_rate_scheme_eligible(Variable):
    label = "Eligible for the VAT flat rate scheme"
    documentation = (
        "Whether the firm may use the flat rate scheme. A firm joining in "
        "the year needs taxable turnover, excluding VAT, of at most "
        "£150,000 (reg 55L). A continuing member "
        "(firm_flat_rate_scheme_continuing_member) stays until its total "
        "income including VAT is over £230,000 (reg 55M(1)(a)), or above "
        "that if its income in the next year is expected to be at most "
        "£191,500 (reg 55M(2), firm_flat_rate_expected_income_next_year). "
        "A firm excluded from the scheme (firm_excluded_from_flat_rate_scheme) "
        "is not eligible, nor is one that sells under the second-hand or "
        "tour operators' margin schemes (firm_margin_scheme_sales or "
        "firm_tour_operators_margin_scheme_sales above 0; VAT Notice 733 "
        "section 3.6), nor one whose income in the next 30 days alone was "
        "expected to be over £230,000 (reg 55M(1)(b), "
        "firm_flat_rate_30_day_income_over_limit, supplied). Both "
        "turnover tests use the year's turnover. The leaving "
        "test leaves out sales of capital goods whose input VAT was claimed "
        "(firm_flat_rate_capital_goods_sales), which are not in flat rate "
        "turnover (reg 55M(3)). Leaving part-way through the year is "
        "handled in firm_vat_liability_if_registered, through "
        "firm_flat_rate_share_of_year_before_leaving. Not modelled: "
        "leaving out of the leaving test other sales of capital assets, "
        "which stay in flat rate turnover."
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
