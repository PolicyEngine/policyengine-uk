from policyengine_uk.model_api import *


class firm_community_pharmacy_income(Variable):
    value_type = float
    entity = Firm
    label = "NHS community pharmacy income (England)"
    documentation = (
        "NHS fees and payments the firm received in the year as a community "
        "pharmacy in England. Formula: items dispensed times the single "
        "activity fee (£1.46, then £1.52), Pharmacy First consultations "
        "times £17, months with 20 to 29 and with 30 or more pathway "
        "consultations times £500 and £1,000, contraception consultations "
        "times £25, emergency contraception consultations times £20, plus "
        "firm_pharmacy_other_nhs_income. Revenue for a service sold to the "
        "state, not support: a term of the firm_public_service_income memo, "
        "which is in no total. Scotland, Wales and Northern Ireland "
        "pharmacy income is in firm_scotland_community_pharmacy_income, "
        "firm_wales_community_pharmacy_income and "
        "firm_ni_community_pharmacy_income."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/government/publications/community-pharmacy-contractual-framework-financial-year-2026-to-2027/community-pharmacy-contractual-framework-financial-year-2026-to-2027"

    def formula(firm, period, parameters):
        p = parameters(period).gov.dhsc.community_pharmacy
        return (
            max_(firm("firm_pharmacy_items_dispensed", period), 0)
            * p.single_activity_fee
            + max_(firm("firm_pharmacy_first_consultations", period), 0)
            * p.pharmacy_first_consultation_fee
            + max_(firm("firm_pharmacy_first_months_20_to_29", period), 0)
            * p.pharmacy_first_payment_20_to_29
            + max_(firm("firm_pharmacy_first_months_30_plus", period), 0)
            * p.pharmacy_first_payment_30_plus
            + max_(firm("firm_pharmacy_contraception_consultations", period), 0)
            * p.contraception_consultation_fee
            + max_(
                firm("firm_pharmacy_emergency_contraception_consultations", period), 0
            )
            * p.emergency_contraception_fee
            + max_(firm("firm_pharmacy_other_nhs_income", period), 0)
        )
