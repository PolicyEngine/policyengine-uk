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
        "consumer credit income above £250,000. A credit union pays the "
        "credit union minimum (£109, £369 or £682 by modified eligible "
        "liabilities) and a small non-directive friendly society £294, in "
        "place of the £1,100 PRA-authorised minimum. An FCA-authorised "
        "person also pays the AP.0 fee, £0.10094 per £1 of its A.2, A.7, "
        "A.13 and CC2 fees. Bases are used as exact amounts: the 'part £ "
        "million' rounding is not modelled. Rates read for 2026/27; earlier "
        "years give 0 and later years carry the 2026/27 rates forward "
        "(carried forward, not a forecast). Not modelled, supply them in "
        "firm_fca_periodic_fees_other_blocks (which may be negative for a "
        "discount; the total is not below 0): other fee blocks and AP.0 on "
        "them, class 1(A) and 1(B) discounts, community finance "
        "organisation minimums, the A.1 dormant asset fund and A.3 UK ISPV "
        "flat fees, and the late-data surcharge."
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
        pra_authorised = firm("firm_is_pra_authorised", period)
        liabilities = base("firm_fees_modified_eligible_liabilities", million)
        pra_minimum = select(
            [
                firm("firm_is_credit_union", period),
                firm("firm_is_small_friendly_society", period),
            ],
            [
                # "£0 - £0.5m", "> £0.5m - £2.0m": a band's top is inclusive.
                p.minimum_fee_credit_union.calc(liabilities, right=True),
                p.minimum_fee_small_friendly_society,
            ],
            default=p.minimum_fee_pra_authorised,
        )
        minimum = where(
            pra_authorised,
            pra_minimum,
            where(pays_full_minimum, p.minimum_fee, 0),
        )
        a2 = p.a2.calc(base("firm_fees_home_finance_transactions", 1))
        a7 = p.a7.calc(base("firm_fees_funds_under_management", million))
        a13 = p.a13.calc(base("firm_fees_advisory_annual_income", thousand))
        tariffs = (
            p.a1.calc(liabilities)
            + a2
            + p.a3_premiums.calc(base("firm_fees_general_insurance_premiums", million))
            + p.a3_liabilities.calc(
                base("firm_fees_general_insurance_liabilities", million)
            )
            + p.a4_premiums.calc(base("firm_fees_life_insurance_premiums", million))
            + p.a4_liabilities.calc(
                base("firm_fees_life_insurance_liabilities", million)
            )
            + a7
            + a13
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
        # AP.0 is in Part 2(a), the fees of FCA-authorised persons only.
        ap0 = where(pra_authorised, 0, p.ap0_rate * (a2 + a7 + a13 + cc2))
        computed = minimum + tariffs + cc1 + cc2 + ap0
        other = firm("firm_fca_periodic_fees_other_blocks", period)
        return max_(where(p.in_force, computed, 0) + other, 0)
