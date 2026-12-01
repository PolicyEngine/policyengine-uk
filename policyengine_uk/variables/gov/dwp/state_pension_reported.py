from policyengine_uk.model_api import *


class state_pension_reported(Variable):
    value_type = float
    entity = Person
    label = "Reported income from the State Pension"
    documentation = (
        "The State Pension a survey reports, as an annual amount: the weekly "
        "amount times 52. basic_state_pension, new_state_pension and "
        "additional_state_pension take it less any age addition "
        "(state_pension_reported_excluding_age_addition) and divide it by 52. "
        "They split the weekly amount at the data year's legislated full rate "
        "for the type the person has in the simulated year, so a dataset must "
        "annualise weekly amounts at 52 weeks. At 365.25 / 7, a full-rate "
        "pensioner reads 0.34% above the full rate and gets the excess as "
        "additional State Pension or a protected payment. The data year is "
        "the year the report was observed: the dataset's first year, or the "
        "simulated year in a simulation without a dataset. A dataset can "
        "supply the data-year split instead (state_pension_flat_share and "
        "state_pension_addon_weekly_base). The model then uses it only for a "
        "person over State Pension age in the data year whose BASIC or NEW "
        "type stays the same, only in a year in which the model's own "
        "formulas give every component and no reform abolishes one, and only "
        "when the data-year type and age checks documented on state_pension_flat_share "
        "and state_pension_addon_weekly_base pass."
    )
    definition_period = YEAR
    unit = GBP

    def formula_2022(person, period, parameters):
        return person("state_pension_reported", period.last_year)
