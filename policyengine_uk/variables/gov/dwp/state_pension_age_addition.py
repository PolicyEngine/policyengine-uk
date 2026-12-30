from policyengine_uk.model_api import *
from policyengine_uk.utils.category_d_state_pension import assessed_category_d_mode
from policyengine_uk.utils.parameters import uk_fiscal_year_period


def state_pension_data_year(person, period) -> int:
    """The year state_pension_reported was observed: the dataset's first year,
    or the period itself in a simulation without a dataset."""
    simulation = person.simulation
    if simulation.dataset is not None:
        try:
            return min(simulation.dataset.years)
        except Exception:
            return period.start.year
    return period.start.year


def over_age_on_basic_state_pension(person, period, age_addition_age):
    """Over the age of 80 with a basic State Pension type. The age addition
    goes to a person over 80 entitled to a retirement pension under the Social
    Security Contributions and Benefits Act 1992 (s.79(1)); a person is over
    an age once they have attained it (s.173). A new State Pension, under Part
    1 of the Pensions Act 2014, is not a pension "under this Act" (s.79(1) as
    amended by the Pensions Act 2014 Sch 12 para 85)."""
    pension_type = person("state_pension_type", period)
    basic = pension_type == pension_type.possible_values.BASIC
    return basic & (person("age", period) >= age_addition_age)


class state_pension_age_addition(Variable):
    label = "State Pension age addition"
    documentation = (
        "The age addition: 25p a week added to a retirement pension under the "
        "Social Security Contributions and Benefits Act 1992 (the basic State "
        "Pension) once its recipient is over 80, and never uprated. A new "
        "State Pension gets none. Entitlement to the pension is read from a "
        "State Pension reported in the data year or, in a simulation given "
        "the components directly, basic or additional State Pension in the "
        "year. The model is annual and, as for State Pension age, reads age "
        "on 6 October, the middle of the fiscal year: a person who turns 80 "
        "by then gets the whole year's addition, and one who turns 80 later "
        "in the year gets none until the next."
        " In the opt-in assessed Category D route, reported receipts are ignored; "
        "known A/B basic, additional/GRB or Category D components establish "
        "receipt within the supported full-year scope."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/79",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/173",
        "https://www.legislation.gov.uk/ukpga/1992/4/schedule/4",
        "https://www.legislation.gov.uk/ukpga/2014/19/schedule/12/paragraph/85",
        "https://www.legislation.gov.uk/uksi/2026/148/article/3/made",
    )

    def formula(person, period, parameters):
        assessed = assessed_category_d_mode(person, period)
        p = parameters(period).gov.dwp.state_pension.age_addition
        from policyengine_uk.utils.state_pension import (
            observation_years,
            observed_report,
        )

        raw = observed_report(person, period, observation_years(person, period))
        reported = raw > 0
        components = (
            add(person, period, ["basic_state_pension", "additional_state_pension"]) > 0
        )
        receives = over_age_on_basic_state_pension(person, period, p.age) & (
            reported | components
        )
        if np.any(assessed):
            fiscal_start = str(uk_fiscal_year_period(period.start.year).start)
            d = parameters(fiscal_start).gov.dwp.state_pension.category_d
            old_cohort = (
                person("state_pension_age_date", period) < d.state_pension_age_before
            )
            assessed_components = add(
                person,
                period,
                [
                    "basic_state_pension",
                    "additional_state_pension",
                    "category_d_state_pension",
                ],
            )
            assessed_receives = (
                old_cohort
                & (person("age", period) >= p.age)
                & (assessed_components > 0)
            )
            receives = where(assessed, assessed_receives, receives)
        from policyengine_uk.utils.state_pension import (
            current_law_state_pension,
            declared_increase,
        )

        addition = receives * p.amount * WEEKS_IN_YEAR
        increase, _ = declared_increase(person, period, parameters)
        if not np.any(increase >= 0):
            return addition
        # A report that the increase leaves too small for the legislated
        # addition holds only the rest of it. A reformed addition is paid in
        # full beside a report that held the legislated one.
        if hasattr(person.simulation.dataset, "years"):
            raw = person("state_pension_reported", period)
        rest = max_(0, raw - increase)
        legislated = current_law_state_pension().age_addition(period).amount
        short = (increase >= 0) & ~assessed & (rest < legislated * WEEKS_IN_YEAR)
        return where(short, min_(addition, rest), addition)
