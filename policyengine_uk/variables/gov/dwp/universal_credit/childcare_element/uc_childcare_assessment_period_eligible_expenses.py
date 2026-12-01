from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import add_months_to_yyyymmdd, birth_day


class uc_childcare_assessment_period_eligible_expenses(Variable):
    value_type = float
    entity = Person
    label = "Eligible Universal Credit childcare charges in an assessment period"
    definition_period = MONTH
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/33",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/34",
    )

    def formula(person, period, parameters):
        year = period.offset(-3).this_year
        start_day = clip(
            person.benunit("uc_childcare_assessment_period_start_day", period),
            1,
            period.stop.day,
        )
        start_date = period.start.year * 10_000 + period.start.month * 100 + start_day
        reported_care_date = person("uc_childcare_assessment_period_care_date", period)
        care_date = where(reported_care_date > 0, reported_care_date, start_date)

        dob = birth_day(person, year)
        year_of_first_september = dob // 10_000 + 16 + (dob % 10_000 >= 901)
        september_cutoff = year_of_first_september * 10_000 + 901
        child_age_limit = parameters(
            year
        ).gov.dwp.universal_credit.elements.child.eligibility.child_age_limit
        child_cutoff = add_months_to_yyyymmdd(dob, child_age_limit * MONTHS_IN_YEAR)
        within_age = (care_date >= dob) & (
            care_date < max_(september_cutoff, child_cutoff)
        )
        responsible = person(
            "is_child_or_qualifying_young_person_for_universal_credit", year
        ) & ~person("is_uc_claimant", year)
        expenses = person("uc_childcare_assessment_period_expenses", period)
        return where(responsible & within_age, max_(expenses, 0), 0)
