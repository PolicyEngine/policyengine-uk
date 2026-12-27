from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_double_taxation_relief_income(Variable):
    value_type = float
    entity = Firm
    label = "Firm foreign income and gains eligible for double taxation relief"
    documentation = (
        "Income and chargeable gains on which the company has suffered "
        "foreign tax for which credit is allowed under double taxation "
        "arrangements or unilateral relief (Taxation (International and "
        "Other Provisions) Act 2010 ss.9 and 18), as UK law measures them: "
        "the amount IG in s.42(2). It is already included in "
        "firm_taxable_trading_profit or firm_non_trading_profits, with no "
        "deduction for the foreign tax and, for a dividend, increased by "
        "any underlying tax taken into account (s.31). Supply it after any "
        "deductions allocated to it under ss.52 to 56; where the company is "
        "free to allocate them (s.52(2)), losses and group relief are taken "
        "to fall on UK profits first, and the model caps the amount at "
        "taxable total profits outside the ring fence. Leave out the profits "
        "of a foreign permanent establishment covered by the branch "
        "exemption election (Corporation Tax Act 2009 s.18A) and exempt "
        "distributions (CTA 2009 Part 9A): they are not in taxable profits "
        "and have no credit (TIOPA 2010 s.18(3A)). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/18",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/31",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/42",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/52",
    )
