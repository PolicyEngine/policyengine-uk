from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fca_periodic_fees(Variable):
    value_type = float
    entity = Firm
    label = "FCA periodic fees"
    documentation = (
        "Periodic fees an authorised firm pays the Financial Conduct "
        "Authority for the fee year (1 April to 31 March; model year Y is "
        "the fee year starting 1 April Y), under FEES 4 Annex 2A: the A.0 "
        "minimum fee (£2,200 for an FCA-authorised person or a firm in CC2, "
        "£1,100 for a PRA-authorised person), the tariffs on the "
        "tariff base above each block's threshold for A.1 (modified "
        "eligible liabilities, by tranche), A.2 (home finance "
        "transactions), A.3 and A.4 (gross written premium plus best "
        "estimate liabilities), A.7 (funds under management) and A.13 "
        "(annual income), the CC1 flat fee and the CC1 and CC2 rates on "
        "consumer credit income above £250,000. Bases are used as exact "
        "amounts: the 'part £ million' rounding is not modelled. Coded for "
        "2026/27 only; other years give 0. Not modelled, supply them in "
        "firm_fca_periodic_fees_other_blocks: other fee blocks, the AP.0 "
        "uplift for FCA-authorised persons, class 1(A) and 1(B) discounts, "
        "lower minimums for credit unions, friendly societies and community "
        "finance organisations, and the late-data surcharge."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s20",)

    def formula(firm, period, parameters):
        p = parameters(period).gov.fca.periodic_fees

        def base(variable, unit):
            return max_(firm(variable, period), 0) / unit

        million, thousand = 1e6, 1e3
        # A firm in CC2 only pays CC2's £2,200 flat fee, the same amount as
        # the A.0 minimum fee; a PRA-authorised firm pays £1,100 instead.
        pays_full_minimum = firm("firm_is_fca_fee_payer", period) | firm(
            "firm_fca_fee_block_cc2", period
        )
        minimum = where(
            firm("firm_is_pra_authorised", period),
            p.minimum_fee_pra_authorised,
            where(pays_full_minimum, p.minimum_fee, 0),
        )
        tariffs = (
            p.a1.calc(base("firm_fees_modified_eligible_liabilities", million))
            + p.a2.calc(base("firm_fees_home_finance_transactions", 1))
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
        credit_income = base("firm_fees_consumer_credit_income", thousand)
        cc1 = where(
            firm("firm_fca_fee_block_cc1", period),
            p.cc1_fee + p.cc1.calc(credit_income),
            0,
        )
        cc2 = where(
            firm("firm_fca_fee_block_cc2", period), p.cc2.calc(credit_income), 0
        )
        computed = minimum + tariffs + cc1 + cc2
        other = max_(firm("firm_fca_periodic_fees_other_blocks", period), 0)
        return where(p.in_force, computed, 0) + other
