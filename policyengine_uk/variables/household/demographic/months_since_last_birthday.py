from policyengine_uk.model_api import *
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.household_subset import whole_population_value
from policyengine_uk.utils.stochastic import splitmix64_uniform, stratified_uniform


class months_since_last_birthday(Variable):
    value_type = float
    entity = Person
    label = "months since last birthday"
    documentation = (
        "Months since the person's most recent birthday, at the middle of the "
        "fiscal year (6 October), from 0 up to 12. With a whole age, this places the "
        "date of birth: the person was born age years and this many months "
        "before 6 October. A fractional age is read as the exact age on 6 "
        "October, whatever this is set to. For a whole age, simulations of a "
        "household situation default to 6, "
        "the middle of the year of age. Microdata records age only in whole "
        "years, so in simulations built from data each single year of age and "
        "sex is spread evenly over the year: records are ordered by a "
        "deterministic hash of the person id and placed by their share of the "
        "group's weight. Datasets and situations can set this directly. "
        "With standard input carry-over settings, recorded values in data-backed "
        "simulations continue beyond the projected dataset years. The "
        "filter_dataset helper carries it into a household extracted from the data, "
        "and a branch holding only some households takes it from the whole "
        "population (utils.household_subset)."
    )
    definition_period = YEAR
    unit = "month"
    # A situation that sets this for some people gives the rest the default
    # rather than the formula, so the default is the middle of the year too.
    default_value = 6

    def formula(person, period, parameters):
        simulation = person.simulation
        variable = simulation.tax_benefit_system.variables["months_since_last_birthday"]
        if (
            built_from_data(simulation)
            and simulation.tax_benefit_system.auto_carry_over_input_variables
            and variable.calculate_output is None
            and variable.uprating is None
            and any(
                source.start <= period.start
                for source in person.get_holder(
                    "months_since_last_birthday"
                ).get_input_periods(simulation.branch_name)
            )
        ):
            # Core selects and carries the current branch's latest actual input.
            # Returning None reaches that path only with the metadata above.
            return None

        # A branch holding only some households (utils.household_subset)
        # keeps each person's place in the whole population's spread.
        whole = whole_population_value(person, "months_since_last_birthday", period)
        if whole is not None:
            return whole
        age = person("age", period)
        whole_years = np.floor(age)
        fraction = age - whole_years
        if built_from_data(person.simulation):
            position = stratified_uniform(
                strata=whole_years * 2 + person("is_male", period),
                draws=splitmix64_uniform(person("person_id", period), salt=2),
                weights=person("person_weight", period),
            )
        else:
            position = np.full(person.count, 0.5)
        return 12 * where(fraction > 0, fraction, position)
