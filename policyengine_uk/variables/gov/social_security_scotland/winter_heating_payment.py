from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.utils.dates import birth_instant, yyyymmdd_to_grid_months
from policyengine_uk.utils.qualifying_week import qualifying_week
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.dwp._legacy_award_payee import (
    is_payee_of_couple_award,
)


class winter_heating_payment(Variable):
    label = "Winter Heating Payment"
    documentation = (
        "One payment for the qualifying claimant or couple, plus one for "
        "each other member with their own qualifying ESA support group "
        "award in the Scottish benefit unit. The model measures child age during the week "
        "starting on the first Monday in November. It uses annual benefits, "
        "employment and disability premiums as proxies for qualifying-week "
        "conditions and accepts direct inputs for mortgage support and the "
        "ESA work-related activity group. Enter esa_includes_support_component "
        "for membership in the qualifying week, as the annual indicator "
        "cannot date a later move into the support group. For partners at "
        "least 20 years apart, enter is_claimant_or_partner for both to "
        "identify their shared award. The family work-related activity "
        "group entry cannot qualify an independent claimant. An explicit "
        "esa_income_report_closed applies to the payee even when only the "
        "family amount is entered."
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
            (benunit("income_support_for_annual_tests", period) > 0)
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
        current = person("esa_income_payable_share", period) == 1
        esa_is_current = benunit.any(claimant & current)
        family_award = benunit("claimant_or_partner_esa_income", period)
        paid = family_award > 0
        on_esa = person("is_on_income_related_esa", period)
        reports = person("esa_income_reported", period)
        reported = reports > 0
        closed = person("esa_income_report_closed", period)
        support = person("esa_includes_support_component", period)
        # Other members claim in their own right. Neither the couple's
        # premiums nor its family-level work-related group apply to them.
        independent = benunit.sum(
            ~claimant & on_esa & reported & ~closed & current & support
        )
        # Regulation 4(3)(e)(ii) asks about the individual awarded ESA.
        # The reform holds the couple's amount without its original payee.
        settings = parameters(benunit.simulation.default_input_period or period)
        holder = claimant
        if not settings.gov.contrib.policyengine.disable_simulated_benefits:
            # Default take-up alone does not establish a UC claim.
            claims = benunit("claims_universal_credit", period)
            uc_claim = (
                (benunit("universal_credit", period) > 0)
                | benunit("claims_uc_at_legacy_closure", period)
                | (
                    claims
                    & is_supplied_input(
                        benunit, "claims_universal_credit", period, claims
                    )
                )
            )
            if not is_supplied_input(
                person, "esa_income_report_closed", period, closed
            ):
                closed = person(
                    "person_legacy_benefits_closed", period
                ) | benunit.project(uc_claim)
            candidates = claimant & ~(reported & closed)
            holder = candidates & on_esa
            # An amount matching only ended reports belongs to those
            # reporters. A distinct family award needs a current payee.
            missing = paid & ~benunit.any(holder)
            if missing.any():
                same_reports = np.isclose(
                    family_award,
                    benunit.sum(claimant * reports).astype(family_award.dtype),
                    rtol=0,
                    atol=HALF_PENNY,
                )
                missing &= ~same_reports | benunit.any(candidates & reported)
                payee = is_payee_of_couple_award(
                    person,
                    period,
                    "esa_income_reported",
                    can_claim=~person("is_SP_age", period),
                    couple=candidates,
                    open_reports=~closed,
                )
                holder = where(benunit.project(missing), payee, holder)
            holder = holder & ~closed
        esa_group = benunit.any(holder & support) | benunit(
            "winter_heating_payment_esa_work_related_activity_group", period
        )
        esa_qualifies = (
            paid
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
        payments = eligible + independent
        return (country == country.possible_values.SCOTLAND) * payments * p.amount
