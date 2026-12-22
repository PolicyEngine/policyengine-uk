from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.geography import Region


class firm_business_energy_scotland_cashback_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Business Energy Scotland SME loan cashback received by the firm"
    documentation = (
        "Cashback paid with the Scottish Government's SME Loan Scheme, run "
        "by Business Energy Scotland. The Scottish Government funds it, so "
        "it is Exchequer support. Formula, for firms in Scotland "
        "(firm_region): the cashback rate times each eligible cost, capped "
        "per type, summed: min(rate x firm_bes_sme_loan_energy_efficiency_cost, "
        "cap.energy_efficiency) + min(rate x "
        "firm_bes_sme_loan_renewable_heat_cost, cap.renewable_heat), with "
        "parameters under gov.scottish_government.business_energy_scotland. "
        "Costs are floored at 0. The scheme pages give no start or end "
        "dates, so the terms are dated from 2026-27, the year the pages were "
        "read: earlier years give 0 (not modelled, not a finding that "
        "nothing was paid), and later years carry the 2026-27 terms "
        "forward, not a forecast. Not modelled: the interest-free loan "
        "itself, which is not income (its interest saving would be support "
        "but needs a reference rate), the SME size test, the payback and "
        "carbon tests, and inspection. The cashback is not netted off any "
        "tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://businessenergyscotland.org/smeloan/",
        "https://businessenergyscotland.org/sme-loan-scheme-faqs/",
    )

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.scottish_government.business_energy_scotland.cashback
        ee_cost = max_(firm("firm_bes_sme_loan_energy_efficiency_cost", period), 0)
        rh_cost = max_(firm("firm_bes_sme_loan_renewable_heat_cost", period), 0)
        cashback = min_(p.rate * ee_cost, p.cap.energy_efficiency) + min_(
            p.rate * rh_cost, p.cap.renewable_heat
        )
        in_scotland = firm("firm_region", period) == Region.SCOTLAND
        return where(in_scotland, cashback, 0)
