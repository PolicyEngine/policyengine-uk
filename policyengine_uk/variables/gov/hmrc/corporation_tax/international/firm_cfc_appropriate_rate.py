from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_cfc_appropriate_rate(Variable):
    value_type = float
    entity = Firm
    label = "Firm appropriate rate for the controlled foreign companies charge"
    documentation = (
        "The appropriate rate in step 5 of Taxation (International and "
        "Other Provisions) Act 2010 s.371BC(1): the rate of corporation tax "
        "applicable to the chargeable company's taxable total profits for "
        "its accounting period (s.371BC(3)). Taken as the small profits rate "
        "where the company's profits are charged at it (augmented profits "
        "not above the lower limit, and not barred by "
        "firm_small_profits_rate_excluded), and otherwise the main rate. "
        "Marginal relief is a deduction from tax charged at the main rate "
        "(Corporation Tax Act 2010 s.18B), not a rate, so a company in the "
        "marginal relief band takes the main rate. HMRC guidance on whether "
        "the small profits rate can be the appropriate rate since April 2023 "
        "was not found; older guidance for the regime before 2013 says it "
        "cannot. A company with no taxable profits, such as a holding "
        "company, takes the small profits rate unless excluded, which is "
        "also unconfirmed. Each firm has one April-to-March accounting period, so the "
        "average of two rates (s.371BC(3)(b)) is not needed. Not modelled: "
        "the policyholders' rate for life insurers (s.371BH)."
    )
    definition_period = YEAR
    unit = "/1"
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/371BC",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/18A",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/18B",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax
        if not p.small_profits_rate_applies:
            return np.full(firm.count, p.main_rate)
        augmented = firm("firm_augmented_profits", period)
        lower = firm("firm_corporation_tax_lower_limit", period)
        excluded = firm("firm_small_profits_rate_excluded", period)
        small = (augmented <= lower) & ~excluded
        return where(small, p.small_profits_rate, p.main_rate)
