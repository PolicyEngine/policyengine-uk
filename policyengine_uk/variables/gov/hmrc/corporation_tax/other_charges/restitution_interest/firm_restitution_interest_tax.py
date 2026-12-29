from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_restitution_interest_tax(Variable):
    value_type = float
    entity = Firm
    label = "Firm corporation tax on restitution interest"
    documentation = (
        "Corporation tax charged on restitution interest "
        "(firm_restitution_interest) at the restitution payments rate of "
        "45% (CTA 2010 Part 8C, section 357YK). No loss, relief or set-off "
        "may be used against it (section 357YL). HMRC deducts the tax when "
        "it pays the interest (section 357YO) and the deduction counts as "
        "paid on account of this liability, so the figure is the gross "
        "liability, not an extra payment. The interest is outside the "
        "supplied profits, so it is not taxed twice."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/357YK",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/357YL",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/357YO",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.other_charges.restitution_interest.rate
        return rate * firm("firm_restitution_interest", period)
