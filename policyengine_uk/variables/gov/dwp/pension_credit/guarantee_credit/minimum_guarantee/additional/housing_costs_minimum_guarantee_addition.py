from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    universal_credit_award,
)
from policyengine_uk.variables.household.income._householder_rent import (
    ctr_commercial_payer,
)
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    _deductions_by_residence,
    resides_with_every_joint_occupier,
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
        "are treated as joint occupiers sharing the same non-dependants. "
        "Exclude adults already deducted under Housing Benefit regulation 55."
    )

    def formula(benunit, period, parameters):
        costs = max_(0, benunit("pension_credit_eligible_housing_costs", period))
        if not costs.any():
            return costs
        weekly_cost_pence = np.ceil(exact_pence(costs) / WEEKS_IN_YEAR)
        rounded_costs = weekly_cost_pence * WEEKS_IN_YEAR / 100
        person = benunit.members
        partners = person("is_claimant_or_partner", period)
        limits = parameters(period).gov.dwp.housing_benefit.non_dep_deduction
        other_family = ~benunit.project(costs > 0)
        non_dep = (
            (person("age", period) >= limits.age_threshold)
            & (
                other_family
                | person("is_benefit_unit_non_dependant_for_legacy_benefits", period)
            )
            & ~ctr_commercial_payer(person, period)
        )
        if not non_dep.any():
            return rounded_costs

        # Paragraph 14(6). Retain the reported HB proxy for unmodelled claims.
        exempt = benunit(
            "housing_benefit_non_dep_deductions_claimant_exempt", period
        ) | benunit.any(partners & (person("housing_benefit_reported", period) > 0))
        guarantee = parameters(period).gov.dwp.pension_credit.guarantee_credit
        scale = guarantee.non_dependant_deduction
        # Other families have no addition. Fix it at zero in a temporary
        # branch so calculating their awards cannot re-enter this guarantee.
        with benunit.simulation.temporary_branch("pc_non_dependants") as branch:
            branch.set_input(
                "housing_costs_minimum_guarantee_addition",
                period,
                np.zeros(benunit.count),
            )
            family = branch.populations["benunit"]
            non_dep = non_dep & ~_deducted_for_housing_benefit(family, period, partners)
            amounts = _deductions(family, period, partners, scale, limits) * non_dep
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
        return where(exempt, rounded_costs, max_(0, rounded_costs - deduction))


def _deductions(benunit, period, partners, scale, limits):
    person = benunit.members
    support = person("income_support_reported", period)
    jsa = person("jsa_income_reported", period)
    esa = person("esa_income_reported", period)
    uc = person("universal_credit_reported", period)
    pc = person("pension_credit_reported", period)
    uc_claimant = person("is_uc_assessed_claimant", period)
    on_uc = (uc > 0) | (
        uc_claimant & (person.benunit("universal_credit_pre_benefit_cap", period) > 0)
    )
    on_support_or_jsa = (
        (support > 0)
        | (jsa > 0)
        | person("is_on_income_support", period)
        | person("is_on_income_based_jsa", period)
    )
    exempt_under_limit = (
        on_support_or_jsa
        | (
            ((esa > 0) | person("is_on_income_related_esa", period))
            & ~person("esa_includes_support_component", period)
        )
        | (on_uc & (person("uc_individual_earned_income", period) <= 0))
    )
    exempt = (
        (pc > 0)
        | person("is_on_pension_credit", period)
        | person("is_in_full_time_education", period)
        | person("in_HE", period)
        | (
            (person("age", period) < limits.income_related_benefit_age_limit)
            & exempt_under_limit
        )
    )
    # Paragraphs 2 and 14(1)-(4), (8). Statutory pay is cash income.
    gross = (
        person("housing_benefit_non_dep_gross_income", period)
        + support
        + jsa
        + esa
        + uc
        + pc
        + person("child_benefit_reported", period)
        + person("child_tax_credit_reported", period)
        + person("working_tax_credit_reported", period)
    )
    # A reported award is already in gross. Add a calculated family
    # award once, only where neither partner reports it.
    child = benunit("child_benefit", period) * ~benunit.any(
        partners & (person("child_benefit_reported", period) > 0)
    )
    award = universal_credit_award(benunit, period) * ~benunit.any(uc > 0)
    couple_uc = benunit.any(partners & uc_claimant)
    # Tax credit reports can establish an existing claim. Use its calculated
    # amount in place of the report, counting each family award only once.
    credits = 0
    for name in ("pension_credit", "working_tax_credit", "child_tax_credit"):
        calculated = benunit(name, period)
        reported = benunit.sum(partners * person(f"{name}_reported", period))
        credits = credits + where(calculated > 0, calculated - reported, 0)
    joint = person.benunit.sum(gross * partners) + benunit.project(
        child + credits + award * couple_uc
    )
    gross = gross + uc_claimant * benunit.project(award * ~couple_uc)
    working = (
        person("weekly_hours", period) >= limits.remunerative_work_hours
    ) & ~on_support_or_jsa
    weekly = where(working, where(partners, joint, gross) / WEEKS_IN_YEAR, 0)
    return where(exempt, 0, scale.calc(max_(0, weekly)) * WEEKS_IN_YEAR)


def _deducted_for_housing_benefit(benunit, period, partners):
    # Paragraph 14(7)(dd). HB computes potential deductions even for owners
    # without rent. Only a claim with eligible rent can use one.
    person = benunit.members
    claim = benunit("would_claim_housing_benefit", period) & benunit(
        "housing_benefit_eligible", period
    )
    if not claim.any():
        return benunit.project(claim)
    charged = (
        claim
        & (benunit("housing_benefit_eligible_rent", period) > 0)
        & (benunit("housing_benefit_non_dep_deductions", period) > 0)
    )
    individual = person("household_benefits_individual_non_dep_deduction", period) > 0
    liable = benunit.any(person("is_liable_for_household_rent", period))
    every = resides_with_every_joint_occupier(benunit, period, rent_liable=liable)
    deducted = individual & every & person.household.any(benunit.project(charged))
    for occupiers, amounts in _deductions_by_residence(
        benunit, period, individual, 0, rent_liable=liable
    ):
        deducted |= (amounts > 0) & person.household.any(
            benunit.project(charged & occupiers)
        )
    # HB takes a single deduction for a couple.
    return deducted | (partners & person.benunit.any(partners & deducted))
