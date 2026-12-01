from policyengine_uk.model_api import *


class is_scp_eligible(Variable):
    label = "Meets the modelled Scottish Child Payment eligibility conditions"
    documentation = (
        "Whether this child meets the model's age, Scottish residence and "
        "qualifying-benefit conditions in a year with a positive payment "
        "rate. The model uses the child's benefit unit to approximate "
        "the responsible adult and checks for a positive annual qualifying "
        "award. For income-based Jobseeker's Allowance and income-related "
        "Employment and Support Allowance it checks only the claimant "
        "and partner. The annual tax credit checks also require ongoing "
        "awards to be active. SSI 2025/195 preserves the qualifying routes "
        "for determinations of periods before 23 June 2025. The separate "
        "would_claim_scp input represents the application condition."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ssi/2020/351/regulation/9",
        "https://www.legislation.gov.uk/ssi/2020/351/regulation/12",
        "https://www.legislation.gov.uk/ssi/2020/351/regulation/14",
        "https://www.legislation.gov.uk/ssi/2020/351/regulation/15",
        "https://www.legislation.gov.uk/ssi/2020/351/regulation/18",
        "https://www.legislation.gov.uk/ssi/2025/195/regulation/13/made",
        "https://www.gov.uk/tax-credits-have-ended",
    )

    def formula(person, period, parameters):
        in_scotland = person.household("country", period).decode_to_str() == "SCOTLAND"
        gov = parameters(period).gov
        p = gov.social_security_scotland.scottish_child_payment
        weekly_amount = p.amount
        scp_available = weekly_amount > 0
        is_eligible_child = person("is_scp_eligible_child", period)
        qb = p.qualifying_benefits
        benunit = person.benunit

        receives_uc = (benunit("universal_credit", period) > 0) & qb.universal_credit
        tax_credits_active = gov.dwp.tax_credits.active
        receives_ctc = (
            (benunit("child_tax_credit", period) > 0)
            & qb.child_tax_credit
            & tax_credits_active
        )
        receives_wtc = (
            (benunit("working_tax_credit", period) > 0)
            & qb.working_tax_credit
            & tax_credits_active
        )
        receives_income_support = (
            benunit("income_support", period) > 0
        ) & qb.income_support
        # Reg. 18(e) and (f) requires a qualifying award for the responsible
        # adult. The model limits these two award checks to the claimant
        # and partner in the benefit unit.
        receives_jsa_income = (
            benunit("claimant_or_partner_jsa_income", period) > 0
        ) & qb.jsa_income
        receives_esa_income = (
            benunit("claimant_or_partner_esa_income", period) > 0
        ) & qb.esa_income
        receives_pension_credit = (
            benunit("pension_credit", period) > 0
        ) & qb.pension_credit

        receives_qualifying_benefit = (
            receives_uc
            | receives_ctc
            | receives_wtc
            | receives_income_support
            | receives_jsa_income
            | receives_esa_income
            | receives_pension_credit
        )

        return (
            in_scotland
            & scp_available
            & is_eligible_child
            & receives_qualifying_benefit
        )
