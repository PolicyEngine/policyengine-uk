from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_instant, grid_months_to_yyyymmdd
from policyengine_uk.variables.gov.dwp.housing_benefit.childcare._dates import (
    calendar_day,
    first_monday_after_birthday,
)


def hb_childcare_assessment_date(benunit, period):
    """Use the supplied assessment date or the middle of the fiscal year."""
    date = benunit("housing_benefit_childcare_assessment_date", period)
    return where(date > 0, date, period.start.year * 10000 + 1006)


def _child_family_status(benunit, period, birth, date):
    person = benunit.members
    supplied_date = benunit.project(
        benunit("housing_benefit_childcare_assessment_date", period) > 0
    )
    annual_status = person("is_child_or_young_person_for_legacy_benefits", period)
    if not supplied_date.any():
        return annual_status

    birthday_16 = birth + 160000
    month_day = birth % 10000
    # Child Benefit regulation 4 includes 1 September for a 31 August birthday.
    continuation_end = (birthday_16 // 10000 + (month_day > 831)) * 10000 + where(
        month_day == 831, 901, 831
    )
    education = person(
        "meets_qualifying_young_person_education_or_training_condition_for_child_benefit",
        period,
    ) & person(
        "meets_qualifying_young_person_entry_condition_for_child_benefit", period
    )
    other_continuation = (
        education
        | person(
            "meets_qualifying_young_person_extension_period_condition_for_child_benefit",
            period,
        )
        | person("is_before_child_benefit_terminal_date", period)
    )
    own_award = (
        person("receives_benefits_in_own_right", period)
        | person("receives_income_support_in_own_right", period)
        | (person("universal_credit_reported", period) > 0)
        | (person("esa_income_reported", period) > 0)
        | (person("esa_contrib_reported", period) > 0)
        | (person("jsa_income_reported", period) > 0)
    )
    dated_status = (
        (date < birthday_16)
        | (
            (date < birth + 200000)
            & ((date <= continuation_end) | other_continuation)
            & ~own_award
        )
    ) & ~(
        person("is_claimant_or_partner", period)
        | person("is_child_or_young_person_placed_with_family", period)
    )
    return where(supplied_date, dated_status, annual_status)


def hb_childcare_children(benunit, period, parameters, date):
    """Identify children eligible for care on the assessment date."""
    person = benunit.members
    day = calendar_day(date)
    birth = grid_months_to_yyyymmdd(birth_instant(person, period))
    limits = parameters(
        period
    ).gov.dwp.housing_benefit.means_test.childcare.child_age_limit
    cut_off = first_monday_after_birthday(birth, limits.standard - 1)
    disability_cut_off = first_monday_after_birthday(birth, limits.disabled - 1)
    certification_end = person(
        "housing_benefit_childcare_disability_certification_end", period
    )
    cessation = calendar_day(certification_end)
    # Paragraph (13) keeps a recent certification through the extended age period.
    previous_certification = (
        (certification_end > 0)
        & (cessation >= cut_off - np.timedelta64(28, "W"))
        & (cessation < disability_cut_off)
    )
    disability_payment = (
        add(
            person,
            period,
            ["dla_sc", "dla_m", "pip_dl", "pip_m", "armed_forces_independence_payment"],
        )
        > 0
    )
    disabled = (
        disability_payment
        | person("is_blind", period)
        | previous_certification
        | person("housing_benefit_childcare_disability_payment_suspended", period)
    )
    eligible = (
        _child_family_status(benunit, period, birth, date)
        & (day >= calendar_day(birth))
        & (day < np.where(disabled, disability_cut_off, cut_off))
    )
    return eligible, birth


def hb_work_interruption_in_progress(person, period, date):
    """Return whether the supplied interruption covers the assessment date."""
    start = person("housing_benefit_childcare_work_interruption_start", period)
    end = person("housing_benefit_childcare_work_interruption_end", period)
    return (start > 0) & (date >= start) & ((end == 0) | (date < end))


def hb_childcare_work_condition(benunit, period, parameters, date):
    """Apply the lone parent and couple work tests, including interruptions."""
    person = benunit.members
    member = person("is_claimant_or_partner", period)
    date = benunit.project(date)
    day = calendar_day(date)
    interruption = person("housing_benefit_childcare_work_interruption", period)
    kinds = interruption.possible_values
    exception = person("housing_benefit_childcare_partner_exception", period)
    exceptions = exception.possible_values
    inpatient_or_custody = (exception == exceptions.HOSPITAL_INPATIENT) | (
        exception == exceptions.CUSTODY
    )

    start = person("housing_benefit_childcare_work_interruption_start", period)
    during = hb_work_interruption_in_progress(person, period, date)
    prior_work = person("housing_benefit_childcare_work_before_interruption", period)
    sickness = (interruption == kinds.SICKNESS_WITH_QUALIFYING_PAYMENT_OR_CREDIT) & (
        day < calendar_day(start) + np.timedelta64(28, "W")
    )
    pay_end = person("housing_benefit_childcare_leave_pay_end", period)
    wtc_end = person("housing_benefit_childcare_wtc_end", period)
    tax_credit_end = parameters(
        period
    ).gov.dwp.housing_benefit.means_test.childcare.wtc_cessation
    award_end = min_(where(wtc_end > 0, wtc_end, tax_credit_end), tax_credit_end)
    leave_end = where(
        (pay_end > 0)
        & (pay_end < tax_credit_end)
        & person("housing_benefit_childcare_wtc_at_leave_pay_end", period),
        max_(pay_end, award_end),
        pay_end,
    )
    parental_leave = (
        interruption == kinds.LISTED_PARENTAL_LEAVE_WITH_PAY_ENTITLEMENT
    ) & ((leave_end == 0) | (date < leave_end))
    away_from_work = (interruption != kinds.NONE) & ((start == 0) | during)
    paid_work = (person("weekly_hours", period) >= 16) & ~away_from_work
    in_work = (
        member
        & ~inpatient_or_custody
        & (paid_work | (during & prior_work & (sickness | parental_leave)))
    )

    pension_age = benunit.project(
        benunit("housing_benefit_pension_age_regulations_apply", period)
    )
    incapacity_payment = (
        add(
            person,
            period,
            [
                "attendance_allowance",
                "sda",
                "dla_sc",
                "dla_m",
                "pip_dl",
                "pip_m",
                "armed_forces_independence_payment",
            ],
        )
        > 0
    )
    birth = grid_months_to_yyyymmdd(birth_instant(person, period))
    incapacitated = (
        (exception == exceptions.INCAPACITY_FACT)
        | incapacity_payment
        | (
            ~pension_age
            & person("housing_benefit_esa_earnings_disregard_group", period)
        )
        | (pension_age & (date >= birth + 800000))
        | (person("housing_benefit_childcare_incapacity_days", period) >= 196)
        | (person("housing_benefit_childcare_limited_capability_days", period) >= 196)
    )
    partner_exception = member & (incapacitated | inpatient_or_custody)
    someone_works = benunit.any(in_work)
    return someone_works & (
        benunit("is_lone_parent", period)
        | (
            benunit("is_couple", period)
            & ~benunit.any(member & ~(in_work | partner_exception))
        )
    )


def hb_itemised_childcare_charges(benunit, period, eligible, birth, date, expenses):
    """Apply the provider and payment rules to the expenses of each child."""
    person = benunit.members
    category = person("housing_benefit_childcare_expense_category", period)
    categories = category.possible_values
    country = benunit.household("country", period)
    northern_ireland = benunit.project(
        country == country.possible_values.NORTHERN_IRELAND
    )
    school = max_(person("housing_benefit_childcare_school_expenses", period), 0)
    excluded = sum(
        max_(person(name, period), 0)
        for name in [
            "housing_benefit_childcare_compulsory_education_expenses",
            "housing_benefit_childcare_partner_expenses",
            "housing_benefit_childcare_relative_at_home_expenses",
            "housing_benefit_childcare_unlisted_provider_expenses",
        ]
    )
    after_exclusions = max_(0, expenses - excluded)
    school = min_(school, after_exclusions)
    school_age = where(northern_ireland, 12, 8)
    school_eligible = date >= birth + 10000 * school_age
    # The other provider categories cover the care outside paragraph (8)(a).
    great_britain_only = (category == categories.GB_REGISTERED_OR_EXEMPT) | (
        category == categories.GB_KINSHIP_CARER
    )
    ordinary_provider = (category != categories.OTHER) & ~(
        northern_ireland & great_britain_only
    )
    return eligible * (
        (after_exclusions - school) * ordinary_provider + school * school_eligible
    )
