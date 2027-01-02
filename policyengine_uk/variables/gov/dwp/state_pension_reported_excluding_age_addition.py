from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import (
    current_law_state_pension,
    declared_increase,
    observation_years,
    observed_report,
    report_age_and_basic_status,
)
from policyengine_uk.variables.gov.dwp.state_pension_age_addition import (
    over_age_on_basic_state_pension,
    state_pension_data_year,
)


class state_pension_reported_excluding_age_addition(Variable):
    label = "reported State Pension excluding the age addition and declared deferral increase"
    documentation = (
        "state_pension_reported less any declared increase and included age addition. "
        "The survey records the State Pension a person receives, which for a "
        "basic State Pension recipient over 80 includes the 25p a week age "
        "addition. basic_state_pension, new_state_pension and "
        "additional_state_pension split this amount, and "
        "state_pension_age_addition pays the addition, so it is neither "
        "counted twice nor uprated as additional pension."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/79"

    def formula(person, period, parameters):
        if state_pension_data_year(person) is None:
            years = observation_years(person, period)
            reported = observed_report(person, period, years)
        else:
            years = np.full(person.count, period.start.year)
            reported = person("state_pension_reported", period)
        increase, _ = declared_increase(person, period, parameters)
        reported = reported - max_(increase, 0)
        # state_pension_reported was observed under the legislated rules, so
        # take off the legislated age addition, not a reformed one, as the
        # components split it at the legislated full rate
        # (PolicyEngine/policyengine-uk#2122).
        included = np.zeros(person.count)
        for year in np.unique(years):
            when = period if year == period.start.year else int(year)
            # The fixed addition's series starts in July 1992.
            addition = current_law_state_pension().age_addition
            p = addition("1992-07-01" if year < 1993 else when)
            if year == period.start.year:
                receives = over_age_on_basic_state_pension(person, when, p.age)
            else:
                age, basic = report_age_and_basic_status(person, period, int(year))
                receives = basic & (age >= p.age)
            included[receives & (years == year)] = p.amount * WEEKS_IN_YEAR
        return max_(reported - included, 0)
