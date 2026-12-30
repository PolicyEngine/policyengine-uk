from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input


# Reg. 13(6). The model does not separate the lower rate of short-term
# Incapacity Benefit, which does not count.
INCAPACITY_BENEFITS = [
    "dla",
    "pip",
    "attendance_allowance",
    "armed_forces_independence_payment",
    "sda",
    "incapacity_benefit",
]


def housing_benefit_can_have_disability_premium(benunit, period):
    """Whether the family has a Housing Benefit award, entered or reported, under
    the working-age regulations. Those for pension age have no disability premium.

    A new claim is tested separately in an isolated calculation. A claimant
    or partner with the generic disability input or a Scottish payment counts
    without an award, because those stand in for facts the model lacks."""
    award = supplied_input(benunit, "housing_benefit", period)
    if award is None:
        award = add(benunit, period, ["housing_benefit_reported"])
    person = benunit.members
    claimant_or_partner = person("is_claimant_or_partner", period)
    pension_age = person("has_attained_state_pension_credit_qualifying_age", period)
    indicator = (
        person("is_disabled_for_benefits", period)
        | (person("adult_disability_payment", period) > 0)
        | (person("child_disability_payment", period) > 0)
    )
    return (
        (award > 0) & ~benunit.any(claimant_or_partner & pension_age)
    ) | benunit.any(claimant_or_partner & indicator)


def new_claim_pays(benunit, period, existing, candidate):
    """Test HB before and after allowing the partner exception (reg. 13(5)).

    HB includes tax credits in income. Fix the exception in a branch so
    neither calculation needs to read back into this formula. Where the
    proposed award would itself end HB, retain the existing result.
    """
    simulation = benunit.simulation

    def payable(name, exception):
        while name in simulation.branches or name == simulation.branch_name:
            name += "_"
        branch = simulation.get_branch(name)
        try:
            branch.set_input("meets_wtc_childcare_partner_exception", period, exception)
            return branch.populations["benunit"]("housing_benefit", period) > 0
        finally:
            simulation.branches.pop(name, None)

    before = payable("hb_before_wtc_exception", existing)
    proposed = candidate & benunit.project(before)
    if not proposed.any():
        return before
    return before & payable("hb_with_wtc_exception", existing | proposed)


class meets_wtc_childcare_partner_exception(Variable):
    value_type = bool
    entity = Person
    label = "Meets a Working Tax Credit partner exception"
    documentation = (
        "Whether a member of a couple meets the incapacity, hospital inpatient, "
        "prison or carer exception. Beside a partner who works 16 hours, it "
        "takes the place of the couple's 24 hours for Working Tax Credit and "
        "of the member's own 16 hours for the childcare element. The "
        "formula uses disability, incapacity and carer awards available in "
        "the model. Supply the condition directly for a qualifying case those "
        "inputs cannot identify: a hospital stay, custody, a disability "
        "premium in Housing Benefit, credits for limited capability for work "
        "after contributory Employment and Support Allowance has ended, or that "
        "allowance after 28 weeks of entitlement. Beside an entitlement to "
        "Severe Disablement Allowance the formula counts the premium "
        "under working-age Housing Benefit and the contributory allowance "
        "itself. A premium for the partner's stopped hospital benefit also "
        "counts. For a new claim Housing Benefit must be positive both "
        "before and after the exception. Before "
        "2015, for which the model has no rates of these benefits, it is the "
        "generic disability input."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/4",
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/13",
    )

    def formula(person, period, parameters):
        # The model has no carer or disability benefit rates before 2015.
        return person("is_disabled_for_benefits", period)

    def formula_2015(person, period, parameters):
        meets_exception = person("is_disabled_for_benefits", period) | person(
            "is_entitled_to_carer_benefit", period
        )
        for benefit in INCAPACITY_BENEFITS:
            meets_exception = meets_exception | (person(benefit, period) > 0)
        # Reg. 13(6)(h): contributory Employment and Support Allowance counts
        # once entitlement to it, or to Severe Disablement Allowance, has lasted
        # 28 weeks. It can take that allowance to nil.
        meets_exception = meets_exception | (
            (person("sda_pre_overlap", period) > 0)
            & (person("esa_contrib", period) > 0)
        )
        # Reg. 13(5): Housing Benefit with a disability premium for this person.
        # An entitlement to Severe Disablement Allowance brings the premium, and
        # it stays when other benefits take the allowance to nil (SI 2006/213
        # Sch. 3 paras 7 and 13).
        benunit = person.simulation.populations["benunit"]
        premium = (person("sda_pre_overlap", period) > 0) & (
            person.benunit("disability_premium", period) > 0
        )
        hospital = person.benunit("housing_benefit_hospital_disability_premium", period)
        if (hospital > 0).any():
            stopped = person(
                "would_receive_aa_or_dla_care_but_for_hospital_stay", period
            ) | person(
                "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
                period,
            )
            premium = premium | (
                (hospital > 0)
                & stopped
                & ~person(
                    "disability_benefit_first_awarded_during_hospital_stay", period
                )
                & ~person("has_attained_state_pension_credit_qualifying_age", period)
            )
        known = housing_benefit_can_have_disability_premium(benunit, period)
        meets_exception = meets_exception | (premium & benunit.project(known))

        wtc = parameters(period).gov.dwp.tax_credits.working_tax_credit
        if wtc.scottish_disability_childcare_exception:
            meets_exception = (
                meets_exception
                | (person("child_disability_payment", period) > 0)
                | (person("adult_disability_payment", period) > 0)
            )
        candidate = (
            premium & ~meets_exception & person("is_claimant_or_partner", period)
        )
        if candidate.any() and parameters(period).gov.dwp.tax_credits.active:
            pension_age = person(
                "has_attained_state_pension_credit_qualifying_age", period
            )
            working_age = ~benunit.any(
                person("is_claimant_or_partner", period) & pension_age
            )
            claims = benunit("would_claim_housing_benefit", period)
            candidate = candidate & benunit.project(working_age & claims)
            if candidate.any():
                pays = new_claim_pays(benunit, period, meets_exception, candidate)
                meets_exception = meets_exception | (candidate & benunit.project(pays))
        return meets_exception
