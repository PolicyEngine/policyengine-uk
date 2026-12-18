from policyengine_uk.model_api import *
from policyengine_uk.utils.special_tax_sites import new_spend_and_hires_open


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
        "from 29 October 2018. Special tax site qualifying expenditure gets "
        "10% a year for 10 years (section 270AA(2A) and (5)): this year's "
        "share in firm_sba_special_tax_site_share, while new spend in the "
        "firm's site can qualify, and the part of the cost brought forward in "
        "firm_sba_special_tax_site_cost_brought_forward. A sale or demolition "
        "part-way through the year and the top-up for pre-April 2020 "
        "allowances (section 270GD) are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/270AA",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/270EA",
        "https://www.legislation.gov.uk/ukpga/2001/2/part/2A/chapter/2A",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc
        rate = (
            p.corporation_tax.capital_allowances.structures_and_buildings_allowance.rate
        )
        site_rate = p.special_tax_sites.capital_allowances.structures_and_buildings_allowance_rate
        share = np.clip(firm("firm_sba_first_year_use_share", period), 0, 1)
        new = firm("firm_capex_structures", period) * share
        site_share = where(
            new_spend_and_hires_open(firm, period, parameters),
            np.clip(firm("firm_sba_special_tax_site_share", period), 0, 1),
            0,
        )
        brought_forward = firm("firm_sba_qualifying_cost_brought_forward", period)
        # No site cost exists before the site rate starts (2021-22).
        site_brought_forward = where(
            site_rate > 0,
            min_(
                max_(firm("firm_sba_special_tax_site_cost_brought_forward", period), 0),
                max_(brought_forward, 0),
            ),
            0,
        )
        site_new = new * site_share
        ordinary = new - site_new + brought_forward - site_brought_forward
        return rate * ordinary + site_rate * (site_new + site_brought_forward)
