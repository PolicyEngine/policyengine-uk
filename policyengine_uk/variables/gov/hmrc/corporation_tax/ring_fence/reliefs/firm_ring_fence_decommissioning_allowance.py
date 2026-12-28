from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_decommissioning_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence decommissioning special allowance"
    documentation = (
        "Special allowance for general decommissioning expenditure in a ring "
        "fence trade: equal to the expenditure under the election "
        "(firm_ring_fence_decommissioning_expenditure), for the year of the "
        "election. It is deducted in computing ring fence profits, so it "
        "reduces both corporation tax on them and the supplementary charge. "
        "Section 330A, which restricts the relief against the charge, does not "
        "apply while the charge is 20% or less. It is left out of energy "
        "profits levy profits, which disregard decommissioning costs. Not "
        "modelled: the limit to expenditure in proportion to the "
        "decommissioning carried out (section 164(5B)) and demolition "
        "receipts. Petroleum revenue tax repaid because of decommissioning is "
        "supplied in firm_petroleum_revenue_tax_carry_back_repayment."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/164",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/330A",
        "https://www.legislation.gov.uk/ukpga/2022/40/section/1",
    )

    def formula(firm, period, parameters):
        return max_(firm("firm_ring_fence_decommissioning_expenditure", period), 0)
