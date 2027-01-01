from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input


# Reg. 13(6). The model does not separate the lower rate of short-term
# Incapacity Benefit, which does not count.
INCAPACITY_BENEFITS = [
    "dla",
    "pip",
    "attendance_allowance_for_annual_tests",
    "armed_forces_independence_payment",
    "sda",
    "incapacity_benefit",
]


def housing_benefit_can_have_disability_premium(benunit, period):
    """Whether the family has a Housing Benefit award, entered or reported, under
    the working-age regulations. Those for pension age have no disability premium.

    Without an entry this is False, not a guess: Housing Benefit counts Working
    Tax Credit as income, so the calculated award can't be read here. A claimant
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
        "(disability_premium) of a family with an entered or reported Housing "
        "Benefit award under the working-age regulations, and the contributory "
        "allowance itself. Before "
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
        # Sch. 3 paras 7 and 13). Housing Benefit counts tax credits as income,
        # so this reads an entered or reported award, not the calculated one.
        benunit = person.simulation.populations["benunit"]
        meets_exception = meets_exception | (
            (person("sda_pre_overlap", period) > 0)
            & (person.benunit("disability_premium", period) > 0)
            & benunit.project(
                housing_benefit_can_have_disability_premium(benunit, period)
            )
        )

        wtc = parameters(period).gov.dwp.tax_credits.working_tax_credit
        if wtc.scottish_disability_childcare_exception:
            meets_exception = (
                meets_exception
                | (person("child_disability_payment", period) > 0)
                | (person("adult_disability_payment", period) > 0)
            )
        return meets_exception
