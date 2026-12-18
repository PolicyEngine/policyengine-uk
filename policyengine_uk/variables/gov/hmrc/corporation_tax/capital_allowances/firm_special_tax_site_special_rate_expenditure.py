from policyengine_uk.model_api import *
from policyengine_uk.utils.special_tax_sites import new_spend_and_hires_open


class firm_special_tax_site_special_rate_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm new special-rate plant claimed under the special tax site allowance"
    documentation = (
        "New special-rate plant and machinery for use primarily in a special "
        "tax site on which a company claims the site first-year allowance "
        "(CAA 2001 s.45O): firm_capex_special_rate_new times "
        "firm_special_tax_site_special_rate_share, from the year the first "
        "site of its kind was designated to the year of its sunset date. Companies "
        "only (Condition E). It is taken out of the annual investment "
        "allowance, the 50% first-year allowance and the special rate pool. "
        "Clawback if use moves outside the site within 5 years (s.45R) is "
        "not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45O",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/52A",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.special_tax_sites.capital_allowances.first_year_allowance_rate
        legal_form = firm("firm_legal_form", period)
        is_company = legal_form == legal_form.possible_values.COMPANY
        share = np.clip(firm("firm_special_tax_site_special_rate_share", period), 0, 1)
        spend = firm("firm_capex_special_rate_new", period)
        available = (
            is_company & new_spend_and_hires_open(firm, period, parameters) & (rate > 0)
        )
        return where(available, share * spend, 0)
