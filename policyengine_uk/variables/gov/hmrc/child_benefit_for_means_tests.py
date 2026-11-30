from policyengine_uk.model_api import *
from policyengine_uk.utils.child_benefit import child_benefit_weeks
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class child_benefit_for_means_tests(Variable):
    label = "Child Benefit at its regular rate for means tests"
    documentation = (
        "The model expresses regular weekly Child Benefit over 52 weeks for "
        "weekly means tests and monthly equivalents. It reads an award "
        "or entitlement supplied as an annual amount on that annual basis."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/73",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/80",
    )

    def formula(benunit, period, parameters):
        amount = benunit("child_benefit", period)
        weeks = child_benefit_weeks(period.start.year)
        if weeks == WEEKS_IN_YEAR or not np.any(amount):
            return amount
        if is_supplied_input(benunit, "child_benefit", period, amount):
            return amount
        entitlement = benunit("child_benefit_entitlement", period)
        if is_supplied_input(benunit, "child_benefit_entitlement", period, entitlement):
            return amount
        return amount * (WEEKS_IN_YEAR / weeks)
