from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class bank_levy(Variable):
    value_type = float
    entity = Firm
    label = "Bank levy"
    documentation = (
        "Bank levy on a bank's chargeable equity and liabilities (Finance "
        "Act 2011 Sch 19). It is nil where the short-term and long-term "
        "amounts together are not more than the firm's share of the £20 "
        "billion allowance; above it, that share is deducted from each "
        "amount pro rata to its size (para 6(2) Steps 2 to 5), and the "
        "short-term liabilities bear 0.1% and the long-term equity and "
        "liabilities 0.05% from 1 January 2021 (Step 7; 0.14% and 0.07% in "
        "2020, para 7). Chargeable periods are taken to be calendar years: "
        "rates are dated 1 January and read at 30 April, so each model year "
        "gets that calendar year's rates and a period that straddles 1 "
        "January is not apportioned. Rates are encoded from 2016; earlier "
        "years read the 2016 rates. Banks only (firm_is_bank). Not modelled: "
        "the derivation of chargeable equity and liabilities, including the "
        "exclusions and netting in Part 4, scaling for a chargeable period "
        "that is not 12 months (Step 6), the double taxation relief and the "
        "levy's interaction with corporation tax (it is not deductible)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_is_bank"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2011/11/schedule/19/paragraph/6",
        "https://www.legislation.gov.uk/ukpga/2011/11/schedule/19/paragraph/7",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.bank_levy
        short_term = max_(firm("firm_bank_levy_short_term_liabilities", period), 0)
        long_term = max_(firm("firm_bank_levy_long_term_liabilities", period), 0)
        total = short_term + long_term
        share = clip(firm("firm_bank_levy_allowance_share", period), 0, 1)
        allowance = p.allowance * share
        # Deducting the allowance pro rata from each amount leaves the same
        # fraction of both: (total - allowance) / total.
        remaining = np.divide(
            total - allowance,
            total,
            out=np.zeros_like(total),
            where=total > 0,
        )
        levy = remaining * (
            p.rate.short_term * short_term + p.rate.long_term * long_term
        )
        return where(total > allowance, levy, 0)
