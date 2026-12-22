from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_reit_financing_cost_charge(Variable):
    value_type = float
    entity = Firm
    label = "Firm UK REIT charge on excess financing costs"
    documentation = (
        "Corporation tax on a UK real estate investment trust whose property "
        "profits (firm_reit_property_profits) are less than 1.25 times its "
        "property financing costs (firm_reit_property_financing_costs). The "
        "excess is the financing costs above those that would give a ratio "
        "of exactly 1.25, capped at 20% of the property profits, and is "
        "charged at the main rate with no loss, expense or allowance set "
        "against it (CTA 2010 section 543). The section does not apply "
        "where the ratio is nil or negative, so the charge is nil where "
        "property profits are not positive. Not modelled: HMRC's power to "
        "waive the charge (section 543(7))."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/543",
        "https://www.gov.uk/hmrc-internal-manuals/investment-funds/ifm22205",
    )

    def formula(firm, period, parameters):
        ct = parameters(period).gov.hmrc.corporation_tax
        p = ct.other_charges.reit
        profits = firm("firm_reit_property_profits", period)
        financing_costs = firm("firm_reit_property_financing_costs", period)
        costs_at_limit = profits / p.financing_cost_ratio_limit
        excess = max_(
            min_(
                financing_costs - costs_at_limit,
                p.financing_cost_charge_cap * profits,
            ),
            0,
        )
        return where(profits > 0, ct.main_rate * excess, 0)
