from policyengine_uk.model_api import *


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

        # Read the first true entry from oldest to newest. Under current law
        # the new State Pension starts on 6 April 2016.
        activation_date = next(
            (
                int(entry.instant_str.replace("-", ""))
                for entry in reversed(sp.new_state_pension.active.values_list)
                if entry.value
            ),
            None,
        )
        if activation_date is None:
            values_if_sp_age = StatePensionType.BASIC
        else:
            # People who attain pensionable age before commencement belong to
            # the basic State Pension cohort (Pensions Act 2014 s.1(2)).
            reached_before_start = person("state_pension_age_date", period) < (
                activation_date
            )
            values_if_sp_age = where(
                reached_before_start, StatePensionType.BASIC, StatePensionType.NEW
            )

        return where(is_sp_age, values_if_sp_age, StatePensionType.NONE)
