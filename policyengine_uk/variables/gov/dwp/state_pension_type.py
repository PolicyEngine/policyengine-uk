from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import (
    basic_split_at_boundary,
    pension_cohort_months,
)
from policyengine_uk.utils.state_pension_age import new_state_pension_start


class StatePensionType(Enum):
    BASIC = "basic"
    NEW = "new"
    NONE = "none"


class state_pension_type(Variable):
    label = "State Pension type"
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = StatePensionType
    default_value = StatePensionType.BASIC

    def formula(person, period, parameters):
        sp = parameters.gov.dwp.state_pension
        is_sp_age = person("is_SP_age", period)

        # The instant the new State Pension was first switched on.
        activation = new_state_pension_start(sp)

        if activation is None:
            values_if_sp_age = where(
                is_sp_age, StatePensionType.BASIC, StatePensionType.NONE
            )
        else:
            # Pensions Act 2014 s.1(2): a person who reaches pensionable age
            # before 6 April 2016 is not entitled to the new State Pension,
            # and stays on the basic State Pension instead.
            first_year = int(activation[:4])
            months_from_start_to_mid_year = 12 * (period.start.year - first_year) + 6
            reached_before_start = (
                pension_cohort_months(person, period, parameters)
                > months_from_start_to_mid_year
            )
            if first_year == 2016 and np.any(is_sp_age & ~reached_before_start):
                reached_before_start |= basic_split_at_boundary(
                    person, period, parameters
                )
            values_if_sp_age = where(
                reached_before_start, StatePensionType.BASIC, StatePensionType.NEW
            )

        return where(is_sp_age, values_if_sp_age, StatePensionType.NONE)
