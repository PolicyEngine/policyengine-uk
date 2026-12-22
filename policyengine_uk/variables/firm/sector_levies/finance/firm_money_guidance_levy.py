from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# Fee blocks whose firms pay the £10 minimum (FEES 7A Annex 1 Part 2) and
# that the model computes.
_MINIMUM_BLOCK_BASES = (
    "firm_fees_modified_eligible_liabilities",
    "firm_fees_home_finance_transactions",
    "firm_fees_general_insurance_premiums",
    "firm_fees_general_insurance_liabilities",
    "firm_fees_life_insurance_premiums",
    "firm_fees_life_insurance_liabilities",
    "firm_fees_funds_under_management",
    "firm_fees_advisory_annual_income",
)


class firm_money_guidance_levy(Variable):
    value_type = float
    entity = Firm
    label = "Money guidance levy (SFGB money advice levy)"
    documentation = (
        "SFGB money advice levy, collected by the FCA for the Money and "
        "Pensions Service under FEES 7A Annex 1, for the fee year starting "
        "1 April of the model year. Coded as the Handbook tariff, not as a "
        "share of a published total (no total or sector base on an HTML "
        "page): the rates for blocks A.1, A.2, A.3, A.4, A.7 and A.13 on "
        "the tariff base above each threshold, plus the £10 minimum levy "
        "for a firm with a positive base in any of them (Part 2), and for "
        "blocks CC.1 and CC.2 a £10 minimum plus a rate on consumer credit "
        "income above £250,000. The minimum is read as payable on top of "
        "the tariff, as with the FCA's A.0 minimum fee; a firm in both CC.1 "
        "and CC.2 pays both. Bases are used as exact amounts. Rates read for 2026/27; earlier years give 0 and later years carry the 2026/27 rates forward (carried forward, not a forecast). "
        "Not modelled: blocks A.9, A.10, "
        "A.14, A.18, A.19, A.21, G.3, G.4, G.10 and G.11, the class 1(A) "
        "and 1(B) discounts and the professional firm discount."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://handbook.fca.org.uk/handbook/fees7a/fees7as5",)

    def formula(firm, period, parameters):
        p = parameters(period).gov.fca.money_guidance_levy

        def base(variable, unit=1):
            return max_(firm(variable, period), 0) / unit

        million, thousand = 1e6, 1e3
        tariffs = (
            p.a1.calc(base("firm_fees_modified_eligible_liabilities", million))
            + p.a2.calc(base("firm_fees_home_finance_transactions"))
            + p.a3_premiums.calc(base("firm_fees_general_insurance_premiums", million))
            + p.a3_liabilities.calc(
                base("firm_fees_general_insurance_liabilities", million)
            )
            + p.a4_premiums.calc(base("firm_fees_life_insurance_premiums", million))
            + p.a4_liabilities.calc(
                base("firm_fees_life_insurance_liabilities", million)
            )
            + p.a7.calc(base("firm_fees_funds_under_management", million))
            + p.a13.calc(base("firm_fees_advisory_annual_income", thousand))
        )
        in_minimum_block = (
            sum(base(variable) > 0 for variable in _MINIMUM_BLOCK_BASES) > 0
        )
        minimum = where(in_minimum_block, p.minimum, 0)
        credit = p.minimum + p.cc.calc(
            base("firm_fees_consumer_credit_income", thousand)
        )
        cc = where(firm("firm_fca_fee_block_cc1", period), credit, 0) + where(
            firm("firm_fca_fee_block_cc2", period), credit, 0
        )
        return where(p.in_force, tariffs + minimum + cc, 0)
