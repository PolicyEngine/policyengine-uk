from policyengine_uk.model_api import *


class tax_credits_relevant_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Relevant income for tax credits"
    documentation = (
        "The income the tax credit income test reads, before a prescribed "
        "benefit lifts the test: the previous year's income, or, where income "
        "has risen or fallen by more than the amount disregarded, the current "
        "year's less or plus that amount. Where "
        "tax_credits_previous_year_income is not entered for the year, it is "
        "the current year's income."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/21/section/7",
        "https://www.legislation.gov.uk/uksi/2002/2008/regulation/5",
    )

    def formula(benunit, period, parameters):
        current = benunit("tax_credits_current_year_income", period)
        name = "tax_credits_previous_year_income"
        # An amount entered for one year says nothing about the next, so one
        # carried forward doesn't count.
        entered = benunit.get_holder(name).get_input_periods(
            benunit.simulation.branch_name
        )
        if not any(source.contains(period) for source in entered):
            return current
        previous = benunit(name, period)
        disregard = parameters(
            period
        ).gov.dwp.tax_credits.means_test.income_change_disregard
        # S.7(3)(a) to (d): the previous year's income, held within the
        # disregards of the current year's.
        relevant = min_(
            max_(previous, current - disregard.rise), current + disregard.fall
        )
        return where(previous >= 0, relevant, current)
