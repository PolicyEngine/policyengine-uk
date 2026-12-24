from policyengine_uk.model_api import *


class northern_ireland_benefit_cap_payment(Variable):
    value_type = float
    entity = BenUnit
    label = "Northern Ireland benefit cap payment"
    documentation = (
        "The Welfare Supplementary Payment that pays Northern Ireland "
        "families with children back what the benefit cap takes off. It "
        "equals the reduction actually made to the award. For Housing "
        "Benefit (SR 2016/178 regulations 4 and 4A) every such family gets "
        "it from 2022-23. In 2016-17 to 2019-20 only continuing claimants "
        "do "
        "(meets_northern_ireland_benefit_cap_payment_continuing_claimant_condition), "
        "and the regulations pay nothing in 2020-21 or 2021-22, apart from "
        "the last weeks of that year. For Universal "
        "Credit (SR 2025/60 regulations 18 and 19) it runs from 2025-26. "
        "Both end with 2027-28. The Department for Communities also made "
        "payments outside the regulations before they covered these cases; "
        "the model leaves those out. In the years to 2019-20 the payment "
        "couldn't rise above the first reduction, which the model doesn't "
        "hold. The Housing Benefit payment also needs the person to have "
        "lived in Northern Ireland on 6 November 2016 (regulation 13(c)), "
        "which the model assumes. The Housing Benefit payment leaves out a "
        "family whose only children are placed with it by a local authority "
        "or for adoption, as the model's Housing Benefit rules do."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/nisr/2016/178/regulation/4",
        "https://www.legislation.gov.uk/nisr/2016/178/regulation/4A",
        "https://www.legislation.gov.uk/nisr/2025/60/regulation/18/made",
        "https://www.legislation.gov.uk/nisr/2025/60/regulation/19/made",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dfc.welfare_supplementary_payment.benefit_cap
        country = benunit.household("country", period)
        in_northern_ireland = country == country.possible_values.NORTHERN_IRELAND
        # The two caps already count a 16-year-old dependant for the whole
        # year, so the payments do too.
        # Nobody is responsible under Universal Credit for a child the local
        # authority looks after (SR 2025/60 regulation 18(6)(b)).
        person = benunit.members
        age = person("age", period)
        sixteen = (age >= 16) & (age < 17) & ~person("is_claimant_or_partner", period)
        has_universal_credit_sixteen_year_old = benunit.any(
            sixteen
            & ~person("is_uc_assessed_claimant", period)
            & ~person("is_looked_after_by_local_authority", period)
            & ~person("receives_benefits_in_own_right", period)
        )
        has_sixteen_year_old = benunit.any(
            sixteen & ~person("is_child_or_young_person_placed_with_family", period)
        )
        has_housing_benefit_child = (
            benunit.any(
                benunit.members("is_child_or_young_person_for_legacy_benefits", period)
            )
            | has_sixteen_year_old
        )
        has_universal_credit_child = (
            benunit(
                "is_responsible_for_child_or_qualifying_young_person_for_universal_credit",
                period,
            )
            | has_universal_credit_sixteen_year_old
        )
        meets_entry_condition = (
            not p.housing_benefit_continuing_claimants_only
        ) | benunit(
            "meets_northern_ireland_benefit_cap_payment_continuing_claimant_condition",
            period,
        )
        # What the cap took off: the award before the cap less the award paid.
        # It reads the paid award because the payment replaces money missing
        # from it: another benefit that rises raises the payment only by
        # lowering that award. The cap's own reduction is the upper limit, so
        # an entered or reformed award doesn't raise the payment.
        housing_benefit_loss = benunit(
            "housing_benefit_pre_benefit_cap", period
        ) - benunit("housing_benefit", period)
        housing_benefit_reduction = max_(
            min_(
                benunit("housing_benefit_benefit_cap_reduction", period),
                housing_benefit_loss,
            ),
            0,
        )
        universal_credit_loss = (
            benunit("universal_credit_pre_benefit_cap", period)
            - benunit("uc_deductions", period)
            - benunit("universal_credit", period)
        )
        universal_credit_reduction = max_(
            min_(
                benunit("uc_benefit_cap_reduction_after_floor", period),
                universal_credit_loss,
            ),
            0,
        )
        housing_benefit_payment = (
            housing_benefit_reduction
            * has_housing_benefit_child
            * meets_entry_condition
            * p.housing_benefit
        )
        universal_credit_payment = (
            universal_credit_reduction * has_universal_credit_child * p.universal_credit
        )
        return where(
            in_northern_ireland, housing_benefit_payment + universal_credit_payment, 0
        )
