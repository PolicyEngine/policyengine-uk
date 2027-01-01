from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_cap import guardian_share, uc_grace_period_share
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.uc_september import september_amount
from policyengine_uk.variables.gov.dwp.housing_benefit.benefit_cap.housing_benefit_benefit_cap_reduction import (
    housing_benefit_reduction,
)


def entered_award_limit(benunit, period, parameters, *, uc):
    """Bound the loss shown by an entered award (SR 2016/178 reg 4A,
    SR 2025/60 reg 19). A supplied reduction takes precedence."""
    award = "universal_credit" if uc else "housing_benefit"
    name = (
        "uc_benefit_cap_reduction_after_floor"
        if uc
        else "housing_benefit_benefit_cap_reduction"
    )
    reduction = benunit(name, period)
    if not is_supplied_input(
        benunit, award, period, benunit(award, period)
    ) or is_supplied_input(benunit, name, period, reduction):
        return reduction
    share = guardian_share(benunit, period, parameters, uc=uc)
    partial = (share > 0) & (share < 1)
    if not partial.any():
        return reduction
    if uc:
        # An entered award can reflect fewer exempt assessment periods
        # than the weekly approximation. Keep the cap and grace bounds.
        grace = uc_grace_period_share(benunit, period, parameters)
        bound = min_(
            benunit("uc_benefit_cap_reduction", period),
            benunit("uc_maximum_reduction", period),
        ) * (1 - grace)
    else:
        # Reg 73CA(1) rounds the weekly limit to pennies. An entered
        # award can therefore show a slightly larger loss than the
        # annual calculation, even with exactly the same exempt weeks.
        limit = benunit("housing_benefit_benefit_cap", period)
        weekly = np.floor(limit * 100 / WEEKS_IN_YEAR + 0.5) / 100
        bound = housing_benefit_reduction(
            benunit, period, parameters, weekly * WEEKS_IN_YEAR
        )
    return where(partial, bound, reduction)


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
        "which the model assumes. For Housing Benefit a child who lives with "
        "the family counts even when a local authority or an adoption agency "
        "placed them there: SR 2016/178 regulation 3(2) borrows the rule on "
        "who is responsible for a child (regulation 18 of SR 2006/405, the "
        "twin of regulation 20 of the Housing Benefit Regulations 2006), and "
        "not the separate rule that keeps a placed child out of the "
        "claimant's household. For Universal Credit nobody is responsible "
        "for a child whom a local authority looks after."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/nisr/2016/178/regulation/3",
        "https://www.legislation.gov.uk/nisr/2016/178/regulation/4",
        "https://www.legislation.gov.uk/nisr/2016/178/regulation/4A",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/20",
        "https://www.legislation.gov.uk/nisr/2025/60/regulation/18/made",
        "https://www.legislation.gov.uk/nisr/2025/60/regulation/19/made",
    )

    @september_amount("northern_ireland_benefit_cap_payment")
    def formula(benunit, period, parameters):
        p = parameters(period).gov.dfc.welfare_supplementary_payment.benefit_cap
        country = benunit.household("country", period)
        in_northern_ireland = country == country.possible_values.NORTHERN_IRELAND
        if not in_northern_ireland.any():
            return benunit.empty_array()
        # Housing Benefit: a child or young person who normally lives with the
        # person, placed there or not (SR 2016/178 regulation 3(2); HB Regs
        # 2006 reg. 20(1)).
        # A person on Income Support, income-based Jobseeker's Allowance or
        # Employment and Support Allowance, or Universal Credit of their own
        # is not a young person (regulation 3(1); HB Regs 2006 reg. 19(2)).
        person = benunit.members
        age = person("age", period)
        own_benefits = person("receives_benefits_in_own_right", period)
        sixteen_year_old = (
            (age >= 16) & (age < 17) & ~person("is_claimant_or_partner", period)
        )
        child = person("is_child_or_qualifying_young_person_for_child_benefit", period)
        has_housing_benefit_child = benunit.any(
            (child | sixteen_year_old) & ~((age >= 16) & own_benefits)
        )
        # Nobody is responsible under Universal Credit for a child the local
        # authority looks after (SR 2025/60 regulation 18(6)(b)).
        has_universal_credit_sixteen_year_old = benunit.any(
            sixteen_year_old
            & (person("uc_pre_september_periods", period) > 0)
            & ~person("is_uc_assessed_claimant", period)
            & ~person("is_looked_after_by_local_authority", period)
            & ~own_benefits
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
                entered_award_limit(benunit, period, parameters, uc=False),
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
                entered_award_limit(benunit, period, parameters, uc=True),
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
