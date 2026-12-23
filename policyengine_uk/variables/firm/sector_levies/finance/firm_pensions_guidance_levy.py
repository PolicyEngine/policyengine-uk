from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_pensions_guidance_levy(Variable):
    value_type = float
    entity = Firm
    label = "Pensions guidance levy (SFGB pensions guidance levy)"
    documentation = (
        "SFGB pensions guidance levy (Pension Wise), collected by the FCA "
        "for the Money and Pensions Service under FEES 7A Annex 3, for the "
        "fee year starting 1 April of the model year: rates for blocks A.1 "
        "(modified eligible liabilities above £10 million), A.4 (gross "
        "written premium above £1 million), A.7 (funds under management "
        "above £10 million) and A.13 (annual income above £100,000). Coded "
        "as the Handbook tariff, not as a share of a published total. Bases "
        "are used as exact amounts. Rates read for 2026/27; earlier years give 0 and later years carry the 2026/27 rates forward (carried forward, not a forecast). "
        "Not modelled: block A.9 (gross income) and the class 1(A) "
        "exclusion in A.7."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://handbook.fca.org.uk/handbook/fees7a/fees7as7",)

    def formula(firm, period, parameters):
        p = parameters(period).gov.fca.pensions_guidance_levy

        def base(variable, unit):
            return max_(firm(variable, period), 0) / unit

        levy = (
            p.a1.calc(base("firm_fees_modified_eligible_liabilities", 1e6))
            + p.a4_premiums.calc(base("firm_fees_life_insurance_premiums", 1e6))
            + p.a7.calc(base("firm_fees_funds_under_management", 1e6))
            + p.a13.calc(base("firm_fees_advisory_annual_income", 1e3))
        )
        return where(p.in_force, levy, 0)
