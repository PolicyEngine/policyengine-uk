from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_taxable_profit import (
    profits_after_losses_and_group_relief,
)


class firm_taxable_profit_outside_ring_fence(Variable):
    value_type = float
    entity = Firm
    label = "Firm taxable total profits other than ring fence profits"
    documentation = (
        "Taxable total profits less ring fence profits: the profits charged "
        "at the standard rates of corporation tax."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/section/18A"

    def formula(firm, period, parameters):
        # Amounts are single precision, so taking large ring fence profits
        # back off the total would lose some of the rest.
        return where(
            firm("firm_ring_fence_chargeable_profits", period) > 0,
            profits_after_losses_and_group_relief(firm, period),
            firm("firm_taxable_profit", period),
        )
