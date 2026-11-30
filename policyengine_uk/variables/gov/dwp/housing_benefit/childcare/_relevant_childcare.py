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
        person("is_child_or_young_person_for_legacy_benefits", period)
        & (day >= calendar_day(birth))
        & (day < np.where(disabled, disability_cut_off, cut_off))
    )
    return eligible, birth


def hb_childcare_work_condition(benunit, period, date):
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
    end = person("housing_benefit_childcare_work_interruption_end", period)
    during = (start > 0) & (date >= start) & ((end == 0) | (date < end))
    prior_work = person("housing_benefit_childcare_work_before_interruption", period)
    sickness = (interruption == kinds.SICKNESS_WITH_QUALIFYING_PAYMENT_OR_CREDIT) & (
        day < calendar_day(start) + np.timedelta64(28, "W")
    )
    pay_end = person("housing_benefit_childcare_leave_pay_end", period)
    wtc_end = person("housing_benefit_childcare_wtc_end", period)
    leave_end = where(
        (pay_end > 0)
        & person("housing_benefit_childcare_wtc_at_leave_pay_end", period),
        wtc_end,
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
    ordinary_provider = (category != categories.OTHER) & (
        ~northern_ireland | (category != categories.GB_REGISTERED_OR_EXEMPT)
    )
    return eligible * (
        (after_exclusions - school) * ordinary_provider + school * school_eligible
    )
