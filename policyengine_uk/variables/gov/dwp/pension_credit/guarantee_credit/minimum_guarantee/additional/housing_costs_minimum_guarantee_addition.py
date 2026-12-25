from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    _sum_of_rounded_shares,
)
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    household_total_over_families,
)


class housing_costs_minimum_guarantee_addition(Variable):
    label = "Housing costs addition to the Pension Credit minimum guarantee"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/6",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II",
    )
    documentation = (
        "Paragraph 13 costs less paragraph 14 deductions. Families entering costs "
        "are treated as joint occupiers sharing the same non-dependants. Reported "
        "Housing Benefit stands for a deduction already made under regulation 55."
    )

    def formula(benunit, period, parameters):
        costs = max_(0, benunit("pension_credit_eligible_housing_costs", period))
        if not costs.any():
            return costs
        person = benunit.members
        partners = person("is_claimant_or_partner", period)
        other_family = person(
            "is_non_dependant_of_household_head", period
        ) & ~benunit.project(costs > 0)
        non_dep = (person("age", period) >= 18) & (
            other_family
            | person("is_benefit_unit_non_dependant_for_legacy_benefits", period)
        )
        if not non_dep.any():
            return costs

        # Paragraph 14(6), (7)(dd). Do not read calculated HB or Pension
        # Credit here, as both awards depend on this guarantee.
        exempt = benunit(
            "housing_benefit_non_dep_deductions_claimant_exempt", period
        ) | benunit.any(partners & (person("housing_benefit_reported", period) > 0))
        guarantee = parameters(period).gov.dwp.pension_credit.guarantee_credit
        scale = guarantee.non_dependant_deduction
        amounts = _deductions(person, period, partners, scale) * non_dep
        # Paragraph 14(3)-(5): one higher amount per couple. Apportion each
        # weekly deduction to the nearest penny by the costs each family pays.
        higher = benunit.project(benunit.max(amounts * partners))
        first = (
            person.get_rank(benunit, benunit.members_position, condition=partners) == 0
        )
        amounts = where(partners, first * higher, amounts)
        share = exact_pence(costs)
        total = household_total_over_families(benunit, share, costs > 0)
        deduction = _sum_of_rounded_shares(benunit, [(amounts, share, max_(total, 1))])
        return where(exempt, costs, max_(0, costs - deduction))


def _deductions(person, period, partners, scale):
    # Use reported awards to avoid a cycle through means-tested benefits.
    support = person("income_support_reported", period)
    jsa = person("jsa_income_reported", period)
    esa = person("esa_income_reported", period)
    uc = person("universal_credit_reported", period)
    pc = person("pension_credit_reported", period)
    on_support_or_jsa = (support > 0) | (jsa > 0)
    exempt_under_25 = (
        on_support_or_jsa
        | ((esa > 0) & ~person("esa_includes_support_component", period))
        | ((uc > 0) & (person("uc_individual_earned_income", period) <= 0))
    )
    exempt = (
        (pc > 0)
        | person("is_in_full_time_education", period)
        | person("in_HE", period)
        | ((person("age", period) < 25) & exempt_under_25)
    )
    # Paragraphs 2 and 14(1)-(4), (8). Exclude payments in kind.
    gross = (
        person("housing_benefit_non_dep_gross_income", period)
        - person("employment_benefits", period)
        + support
        + jsa
        + esa
        + uc
        + pc
        + person("child_benefit_reported", period)
        + person("child_tax_credit_reported", period)
        + person("working_tax_credit_reported", period)
    )
    joint = person.benunit.sum(gross * partners)
    working = (person("weekly_hours", period) >= 16) & ~on_support_or_jsa
    weekly = where(working, where(partners, joint, gross) / WEEKS_IN_YEAR, 0)
    return where(exempt, 0, scale.calc(max_(0, weekly)) * WEEKS_IN_YEAR)
