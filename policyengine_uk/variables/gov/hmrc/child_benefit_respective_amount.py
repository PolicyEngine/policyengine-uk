from calendar import MONDAY, monthrange

from policyengine_uk.model_api import *
from policyengine_uk.utils.monthly_facts import fiscal_year
from policyengine_uk.utils.supplied_inputs import supplied_input, supplied_input_periods


def monthly_route(person, name, year, month):
    """People with months on this route, and those covered this month."""
    entered = active = False
    for source in supplied_input_periods(person, name):
        if source.unit == MONTH and fiscal_year(source) == year:
            value = supplied_input(person, name, source)
            entered = entered | value
            if source == month:
                active = value
    return entered, active


class child_benefit_respective_amount(Variable):
    label = "Child Benefit (respective amount)"
    documentation = "The amount of this benefit unit's Child Benefit which is in respect of this person"
    entity = Person
    definition_period = MONTH
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/part/IX",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/147",
        "https://www.legislation.gov.uk/uksi/2006/965/regulation/2",
    )
    defined_for = "is_child_benefit_payable_for_person"

    def formula(person, period, parameters):
        eligible = True
        if parameters(
            period
        ).gov.contrib.ubi_center.basic_income.interactions.withdraw_cb:
            eligible &= (
                person.benunit.sum(person("basic_income", period.this_year)) == 0
            )
        is_eldest = person("child_benefit_child_index", period.this_year) == 1
        child_benefit = parameters(period).gov.hmrc.child_benefit.amount
        amount = where(is_eldest, child_benefit.eldest, child_benefit.additional)
        usual = eligible * amount * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        year = period.this_year
        # Core sums January to December under the fiscal year's label.
        month = period.offset(1, YEAR) if period.start.month < 4 else period
        terminal = "is_before_child_benefit_terminal_date"
        extension = "is_in_child_benefit_extension_period"
        dated, before = monthly_route(person, terminal, year, month)
        extended, during = monthly_route(person, extension, year, month)
        if not np.any(dated | extended):
            return usual

        # Regs 3 and 4, and either route entered annually, still cover
        # the whole year. Reg 5 has its own age and work restrictions.
        extension_allowed = person(
            "meets_qualifying_young_person_extension_period_condition_for_child_benefit",
            year,
        )
        full = (
            person("is_child_for_child_benefit", year)
            | person("is_before_first_september_following_16th_birthday", year)
            | (
                person(
                    "meets_qualifying_young_person_education_or_training_condition_for_child_benefit",
                    year,
                )
                & person(
                    "meets_qualifying_young_person_entry_condition_for_child_benefit",
                    year,
                )
            )
            | (person(terminal, year) & np.logical_not(dated))
            | (extension_allowed & np.logical_not(extended))
        )
        payable = person("is_child_benefit_payable_for_person", year)
        monthly = payable & ~full & (dated | (extended & extension_allowed))
        current = payable & (~monthly | before | (during & extension_allowed))
        # The higher rate passes to the next child in an uncovered week.
        ages = -person("age", year)
        first = person.get_rank(person.benunit, ages, condition=current) == 0
        weekday, days = monthrange(month.start.year, month.start.month)
        mondays = (days + (weekday - MONDAY - 1) % 7) // 7
        rate = where(first, child_benefit.eldest, child_benefit.additional)
        # A full-year sibling still gets 52 weeks, even when the twelve
        # calendar months contain 53 Mondays. Transfer only the premium
        # for the weeks when an older leaver qualifies.
        first_full = (
            person.get_rank(person.benunit, ages, condition=payable & ~monthly) == 0
        )
        premium = child_benefit.eldest - child_benefit.additional
        annual_rate = child_benefit.additional + first_full * premium
        annual = annual_rate * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        annual -= (first_full & ~first) * premium * mondays
        mixed = where(monthly, current * rate * mondays, annual)
        return where(person.benunit.any(monthly), eligible * mixed, usual)
