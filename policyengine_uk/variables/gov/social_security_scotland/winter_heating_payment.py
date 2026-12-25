from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_instant, yyyymmdd_to_grid_months
from policyengine_uk.utils.qualifying_week import qualifying_week
from policyengine_uk.variables.gov.dwp._legacy_award_payee import (
    holds_couple_esa_award,
)


class winter_heating_payment(Variable):
    label = "Winter Heating Payment"
    documentation = (
        "One payment to the qualifying claimant or couple in a Scottish "
        "benefit unit. The model measures child age during the week "
        "starting on the first Monday in November. It uses annual benefits, "
        "employment and disability premiums as proxies for qualifying-week "
        "conditions and accepts direct inputs for mortgage support and the "
        "ESA work-related activity group."
    )
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2023/16/regulation/4",
        "https://www.legislation.gov.uk/ssi/2023/16/regulation/9",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.social_security_scotland.winter_heating_payment
        if p.amount == 0:
            return 0
        country = benunit.household("country", period)
        person = benunit.members
        start, end = qualifying_week(period.start.year, 11, 1)
        birth = birth_instant(person, period)
        youngest_birth = yyyymmdd_to_grid_months(int(end.strftime("%Y%m%d")))
        oldest_birth = yyyymmdd_to_grid_months(int(start.strftime("%Y%m%d"))) - (
            p.young_child_age_limit * MONTHS_IN_YEAR
        )
        young_child = benunit.any((birth > oldest_birth) & (birth <= youngest_birth))
        claimant = person("is_claimant_or_partner", period)
        employment_status = person("employment_status", period)
        employment = employment_status.possible_values
        in_employment = (
            (employment_status == employment.FT_EMPLOYED)
            | (employment_status == employment.PT_EMPLOYED)
            | (person("employment_income", period) > 0)
            | person("uc_is_in_gainful_self_employment", period)
        )
        disabled_child_element = benunit.any(
            (person("uc_individual_disabled_child_element", period) > 0)
            | (person("uc_individual_severely_disabled_child_element", period) > 0)
        )
        limited_capability = person("uc_limited_capability_for_work", period)
        nonworking_uc_qualifier = benunit.any(
            claimant
            & ~in_employment
            & (benunit.project(young_child) | limited_capability)
        )
        uc_qualifies = (benunit("universal_credit", period) > 0) & (
            disabled_child_element | nonworking_uc_qualifier
        )
        pension_credit = benunit("pension_credit", period) > 0
        disability = benunit("disability_premium", period) > 0
        severe_disability = benunit("severe_disability_premium", period) > 0
        enhanced_disability = benunit("enhanced_disability_premium", period) > 0
        pensioner = benunit.any(claimant & person("is_SP_age", period))
        disabled_child_tax_credit = (benunit("child_tax_credit", period) > 0) & (
            (benunit("CTC_disabled_child_element", period) > 0)
            | (benunit("CTC_severely_disabled_child_element", period) > 0)
        )
        is_or_jsa_qualifies = (
            (benunit("income_support", period) > 0)
            | (benunit("claimant_or_partner_jsa_income", period) > 0)
        ) & (
            young_child
            | disability
            | severe_disability
            | pensioner
            | disabled_child_tax_credit
        )
        # An ESA award payable only up to the July 2026 abolition is no
        # longer in payment for the November qualifying week.
        esa_is_current = benunit.any(
            claimant & (person("esa_income_payable_share", period) == 1)
        )
        # Reg 4(3)(e)(ii) asks about the group of the individual awarded the
        # allowance, not their partner's.
        # disable_simulated_benefits keeps the dataset year's award without its
        # holder (#3568), so there either member's component counts.
        held = parameters(period).gov.contrib.policyengine.disable_simulated_benefits
        holder = claimant if held else holds_couple_esa_award(benunit, period)
        esa_group = benunit.any(
            holder & person("esa_includes_support_component", period)
        ) | benunit("winter_heating_payment_esa_work_related_activity_group", period)
        esa_qualifies = (
            (benunit("claimant_or_partner_esa_income", period) > 0)
            & esa_is_current
            & (
                young_child
                | severe_disability
                | enhanced_disability
                | pensioner
                | disabled_child_tax_credit
                | esa_group
            )
        )
        mortgage_interest = benunit(
            "winter_heating_payment_mortgage_interest_eligible", period
        )
        eligible = (
            pension_credit
            | uc_qualifies
            | is_or_jsa_qualifies
            | esa_qualifies
            | mortgage_interest
        )
        return (country == country.possible_values.SCOTLAND) * eligible * p.amount
