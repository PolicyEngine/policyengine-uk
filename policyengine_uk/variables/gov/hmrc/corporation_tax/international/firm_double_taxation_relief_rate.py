from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_double_taxation_relief_rate(Variable):
    value_type = float
    entity = Firm
    label = "Firm rate of corporation tax for the double taxation relief limit"
    documentation = (
        "The rate R in the limit on credit for foreign tax (Taxation "
        "(International and Other Provisions) Act 2010 s.42(2)): the rate of "
        "corporation tax payable by the company, before any credit for "
        "foreign tax, on its income and gains for the accounting period. "
        "Taken as the company's average rate on profits outside the ring "
        "fence: corporation tax before credits less corporation tax on ring "
        "fence profits, divided by taxable total profits outside the ring "
        "fence. That is the small profits rate or the main rate, and for a "
        "company with marginal relief the main rate less the relief per "
        "pound of profit, an approximation: no HMRC guidance on R under "
        "marginal relief was found. Nil where there are no such profits."
    )
    definition_period = YEAR
    unit = "/1"
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/42",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/18B",
    )

    def formula(firm, period, parameters):
        taxable = firm("firm_taxable_profit_outside_ring_fence", period)
        tax = firm("corporation_tax_before_credits", period) - firm(
            "firm_ring_fence_corporation_tax", period
        )
        return np.divide(
            tax,
            taxable,
            out=np.zeros_like(taxable),
            where=taxable > 0,
        )
