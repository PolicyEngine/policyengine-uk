from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income.housing_benefit_specified_or_temporary_accommodation_disregard import (
    hb_uses_annual_override,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.entitlement.housing_benefit_social_sector_allowed_bedrooms import (
    bedrooms_with_joint_care_rule,
    housing_benefit_social_sector_allowed_bedrooms,
    joint_care_rule,
)
from policyengine_uk.variables.gov.dwp.social_sector_size_criteria._size_criteria import (
    is_in_northern_ireland,
    size_criteria_segments,
    social_sector_renter,
    spare_bedroom_rate,
)


def housing_benefit_rent_less_meals(benunit, period):
    return max_(
        0,
        benunit("benunit_rent", period)
        - benunit("housing_benefit_meals_deduction", period),
    )


def hb_social_sector_reduction_segments(benunit, period):
    """Yield annualised reduction rates and the shares of the year they apply."""
    bedrooms = benunit.value_from_first_person(
        benunit.members.household("num_bedrooms", period)
    )
    applies = social_sector_renter(benunit, period) & (bedrooms > 0)
    if applies.any():
        person = benunit.members
        claimant = person("is_claimant_or_partner", period)
        has_reached_pension_age = person(
            "has_attained_state_pension_credit_qualifying_age", period
        )
        pension_age = benunit.any(claimant & has_reached_pension_age)
        deemed_under = benunit.any(claimant & ~has_reached_pension_age) & benunit(
            "housing_benefit_social_sector_pension_age_deemed_under", period
        )
        applies &= (
            ~(pension_age & ~deemed_under)
            & ~benunit("LHA_eligible", period)
            & ~benunit("housing_benefit_social_sector_accommodation_exempt", period)
            & ~benunit("housing_benefit_social_sector_tenancy_exempt", period)
        )
    if not applies.any():
        yield 0, 1
        return

    rent = housing_benefit_rent_less_meals(benunit, period)
    pre_1996 = benunit("housing_benefit_social_sector_pre_1996_tenancy", period)
    northern_ireland = is_in_northern_ireland(benunit, period)
    pre_1996 = pre_1996 & ~northern_ireland
    sanctuary = benunit("meets_social_sector_sanctuary_scheme_exemption", period)
    remaining_protection = np.clip(
        benunit("housing_benefit_social_sector_rent_protection_share", period), 0, 1
    )
    protected_rent = benunit("housing_benefit_social_sector_protected_rent", period)

    bedroom_name = "housing_benefit_social_sector_allowed_bedrooms"
    supplied_bedrooms = hb_uses_annual_override(
        benunit,
        period,
        bedroom_name,
        housing_benefit_social_sector_allowed_bedrooms.formula,
    )
    for rates, share, in_force in size_criteria_segments(
        benunit,
        period,
        "hb",
        "gb_pre_1996_saving",
        "hb_joint_care_rule_in_gb",
        "hb_joint_care_rule_in_ni",
    ):
        affected = (
            applies
            & in_force
            & (rent > 0)
            & ~(pre_1996 & rates.gb_pre_1996_saving)
            & ~(sanctuary & rates.sanctuary_scheme_exemption)
        )
        if not affected.any():
            yield 0, share
            continue

        allowed = (
            benunit(bedroom_name, period)
            if supplied_bedrooms
            else bedrooms_with_joint_care_rule(
                benunit, period, joint_care_rule(northern_ireland, rates)
            )
        )
        reduction = where(
            affected, rent * spare_bedroom_rate(rates, bedrooms, allowed), 0
        )
        # Protection starts with the first applicable segment of the year.
        protected_share = where(affected, min_(remaining_protection, share), 0)
        remaining_protection = remaining_protection - protected_share
        if protected_share.any():
            protected_reduction = min_(reduction, max_(rent - protected_rent, 0))
            yield protected_reduction, protected_share
            yield reduction, share - protected_share
        else:
            yield reduction, share


class housing_benefit_social_sector_size_criteria_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit social sector size criteria reduction"
    documentation = (
        "Annual reduction in eligible social rent before non-dependant "
        "deductions and the income taper. Apply the percentage to the "
        "claimant's rent share after excluding ineligible meals. Applying "
        "the percentage to that share gives the same amount as reducing "
        "the whole eligible rent and then apportioning it. Keep the "
        "protected amount of eligible rent during qualifying protection."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/B13",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/B14",
    )

    def formula(benunit, period, parameters):
        return sum(
            amount * share
            for amount, share in hb_social_sector_reduction_segments(benunit, period)
        )


def hb_size_criteria_award_segments(benunit, period):
    name = "housing_benefit_social_sector_size_criteria_reduction"
    if hb_uses_annual_override(
        benunit,
        period,
        name,
        housing_benefit_social_sector_size_criteria_reduction.formula,
    ):
        yield benunit(name, period), 1
    else:
        yield from hb_social_sector_reduction_segments(benunit, period)
