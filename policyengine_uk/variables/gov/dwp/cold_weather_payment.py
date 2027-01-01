from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_instant, yyyymmdd_to_grid_months
from policyengine_uk.variables.gov.dwp._legacy_award_payee import (
    is_payee_of_couple_award,
)


class cold_weather_payment(Variable):
    label = "Cold Weather Payment"
    documentation = (
        "Cold Weather Payments to the claimant or couple over the winter, "
        "and to anyone else in the benefit unit with an award of "
        "income-related Employment and Support Allowance of their own: "
        "the amount for one cold period times the periods where they live "
        "(cold_weather_payment_periods). England and Wales, Northern Ireland "
        "under its own matching regulations, and Scotland until winter "
        "2021-22 (gov.dwp.cold_weather_payment.scotland_in_scheme), whatever "
        "number of periods is entered. Pension Credit qualifies alone. Universal Credit qualifies "
        "with a disabled child amount, or where no claimant is in work and "
        "one has limited capability for work or the family has a child under "
        "5. In Great Britain in 2015-16 and 2016-17 the limited capability "
        "route requires a UC health element or a carer element in its place. "
        "Enter zero for the health elements if the wait covers the winter's "
        "cold periods; otherwise enter the amount paid in the year. With an "
        "entered carer element, enter uc_carer_element_included_for_claimant "
        "too. "
        "The model cannot distinguish a carer waiting for the lower element "
        "from one whose carer element displaced it. "
        "Income Support, income-based Jobseeker's Allowance and "
        "income-related Employment and Support Allowance qualify with a "
        "child under 5, a disability or pensioner premium or a child tax "
        "credit disability element, and Employment and Support Allowance "
        "also where the person whose award it is belongs to either group. "
        "Someone outside the couple with their own award qualifies through "
        "the support group alone. The model uses annual awards, work and "
        "premiums for the conditions on the day, and the child's age on 15 "
        "January, the middle of the winter. It reads mortgage interest "
        "support and the work-related activity group from inputs, and "
        "doesn't model the exclusion of care home residents."
    )
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1988/1724/regulation/1A",
        "https://www.legislation.gov.uk/uksi/1988/1724/regulation/3",
        "https://www.legislation.gov.uk/uksi/2022/1018/article/2",
        "https://www.legislation.gov.uk/nisr/2010/344/regulation/2",
        "https://www.gov.uk/cold-weather-payment/eligibility",
        "https://www.nidirect.gov.uk/articles/cold-weather-payment",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.cold_weather_payment
        person = benunit.members
        birth = birth_instant(person, period)
        mid_winter = yyyymmdd_to_grid_months((period.start.year + 1) * 10_000 + 115)
        young_child = (
            birth > mid_winter - p.young_child_age_limit * MONTHS_IN_YEAR
        ) & (birth <= mid_winter)

        # Universal Credit: regulation 1A(3)(a) and (f), (6) and (7).
        uc_young_child = benunit.any(
            young_child
            & person("is_child_or_qualifying_young_person_for_universal_credit", period)
        )
        uc_claimant = person("is_uc_single_or_joint_claimant", period)
        in_work = person("is_employed_or_holds_office", period) | person(
            "uc_is_in_gainful_self_employment", period
        )
        no_claimant_in_work = ~benunit.any(uc_claimant & in_work)
        country = benunit.household("country", period)
        limited = uc_claimant & person("uc_limited_capability_for_work", period)
        capability_route = benunit.any(limited)
        if p.uc_health_element_required:
            # UC regs 28 and 29(4): only the lower element can be displaced
            # by caring, and only for the claimant who gets the carer element.
            health_amount = (benunit("uc_LCW_element", period) > 0) | (
                benunit("uc_LCWRA_element", period) > 0
            )
            displaced = (benunit("uc_carer_element", period) > 0) & benunit.any(
                limited
                & ~person("uc_limited_capability_for_WRA", period)
                & person("uc_carer_element_included_for_claimant", period)
            )
            capability_route = where(
                country == country.possible_values.NORTHERN_IRELAND,
                capability_route,
                health_amount | displaced,
            )
        disabled_child_amount = benunit.any(
            (person("uc_individual_disabled_child_element", period) > 0)
            | (person("uc_individual_severely_disabled_child_element", period) > 0)
        )
        uc_qualifies = (benunit("universal_credit", period) > 0) & (
            disabled_child_amount
            | (no_claimant_in_work & (uc_young_child | capability_route))
        )

        # The legacy benefits: regulation 1A(3)(a) to (e).
        claimant = person("is_claimant_or_partner", period)
        premium = (
            add(
                benunit,
                period,
                ["severe_disability_premium", "enhanced_disability_premium"],
            )
            > 0
        ) | benunit.any(claimant & person("is_SP_age", period))
        disabled_child_tax_credit = (benunit("child_tax_credit", period) > 0) & (
            add(
                benunit,
                period,
                ["CTC_disabled_child_element", "CTC_severely_disabled_child_element"],
            )
            > 0
        )
        legacy_young_child = benunit.any(
            young_child & person("is_child_or_young_person_for_legacy_benefits", period)
        )
        family_or_premium = legacy_young_child | premium | disabled_child_tax_credit
        is_or_jsa_qualifies = (
            (benunit("income_support_for_annual_tests", period) > 0)
            | (benunit("claimant_or_partner_jsa_income", period) > 0)
        ) & (family_or_premium | (benunit("disability_premium", period) > 0))
        # An award payable only up to the abolition of income-related
        # Employment and Support Allowance in 2026 ends before the winter.
        esa_is_current = benunit.any(
            claimant & (person("esa_income_payable_share", period) == 1)
        )
        # Only the group of the person awarded the allowance counts.
        holder = is_payee_of_couple_award(
            person,
            period,
            "esa_income_reported",
            can_claim=~person("is_SP_age", period),
        )
        # If both report an award, disregard a former component when the
        # other payee still has an open report. A held award can outlast both.
        current = holder & ~person("esa_income_report_closed", period)
        holder = where(person.benunit.any(current), current, holder)
        esa_group = benunit.any(
            holder & person("esa_includes_support_component", period)
        ) | benunit("winter_heating_payment_esa_work_related_activity_group", period)
        esa_qualifies = (
            (benunit("claimant_or_partner_esa_income", period) > 0)
            & esa_is_current
            & (family_or_premium | esa_group)
        )

        # Owner-occupier loan payments: regulation 1A(2)(f) and (g), (3)(g).
        mortgage_interest = benunit(
            "winter_heating_payment_mortgage_interest_eligible", period
        )
        eligible = (
            (benunit("pension_credit", period) > 0)
            | uc_qualifies
            | is_or_jsa_qualifies
            | esa_qualifies
            | mortgage_interest
        )
        # Regulation 1A(2)(d) and (3)(e)(ii): anyone else, such as a grown-up
        # child, with an award of their own that is still payable and in the
        # support group is a separate person who qualifies.
        own_esa_qualifies = (
            ~claimant
            & person("is_on_income_related_esa", period)
            & (person("esa_income_payable_share", period) == 1)
            & person("esa_includes_support_component", period)
        )
        payments = eligible + benunit.sum(own_esa_qualifies)
        # Regulation 1A(8) ends the scheme for homes in Scotland, so a number of
        # periods entered there pays nothing after it.
        in_scheme = (country != country.possible_values.SCOTLAND) | p.scotland_in_scheme
        periods = max_(0, benunit.household("cold_weather_payment_periods", period))
        return payments * in_scheme * periods * p.amount
