from policyengine_uk.model_api import *


class firm_structures_and_buildings_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm structures and buildings allowance"
    documentation = (
        "Straight-line structures and buildings allowance on the qualifying "
        "cost of non-residential structures in qualifying use: a full year's "
        "allowance on earlier years' cost, and on this year's cost the part "
        "of the year from the later of first qualifying use and the spend "
        "(section 270EA(3), input firm_sba_first_year_use_share, default a "
        "full year). The rate is day-weighted, so 2018-19 has 2% x 154/365 "
        "from 29 October 2018. The enhanced rate on special tax sites, a sale "
        "or demolition part-way through the year and the top-up for "
        "pre-April 2020 allowances (section 270GD) are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/270AA",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/270EA",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.capital_allowances.structures_and_buildings_allowance.rate
        share = np.clip(firm("firm_sba_first_year_use_share", period), 0, 1)
        new = firm("firm_capex_structures", period) * share
        brought_forward = firm("firm_sba_qualifying_cost_brought_forward", period)
        return rate * (new + brought_forward)
