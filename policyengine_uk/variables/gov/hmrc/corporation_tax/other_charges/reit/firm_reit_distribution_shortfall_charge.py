from policyengine_uk.model_api import *


class firm_reit_distribution_shortfall_charge(Variable):
    value_type = float
    entity = Firm
    label = "Firm UK REIT charge on a distribution shortfall"
    documentation = (
        "Corporation tax on a UK real estate investment trust that "
        "distributes less than 90% of its property rental profits in time: "
        "the main rate times 90% of "
        "firm_reit_distributable_property_profits less "
        "firm_reit_property_distributions (CTA 2010 ss.564 and 565). No "
        "loss, deficit, expense or allowance is set against it (s.564(9)). "
        "Not modelled: the rule that UK REIT investment profits are "
        "distributed in full, which does not enter the s.565 amount, and "
        "later distributions after an increase in the profits (s.530A), "
        "which the firm includes in its distributions."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/564",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/565",
    )

    def formula(firm, period, parameters):
        ct = parameters(period).gov.hmrc.corporation_tax
        required = ct.other_charges.reit.distribution_requirement * max_(
            firm("firm_reit_distributable_property_profits", period), 0
        )
        distributed = max_(firm("firm_reit_property_distributions", period), 0)
        return ct.main_rate * max_(required - distributed, 0)
