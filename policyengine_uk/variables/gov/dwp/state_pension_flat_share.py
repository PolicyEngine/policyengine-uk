from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import (
    FLAT_SHARE,
    SPLIT_REFORM_GUIDANCE,
    state_pension_split_input,
)


class state_pension_flat_share(Variable):
    label = "State Pension share of the full rate in the data year"
    documentation = (
        "Microcosm can supply the part of the reported State Pension linked to the "
        "full rate, as a share of the legislated full rate for the person's data-year "
        "pension type. Exclude the age addition. Supply it with "
        "state_pension_addon_weekly_base for the data year itself; the model ignores "
        "either part supplied for another year. The data year is the first year of the "
        "dataset or, in a simulation without a dataset, the year being calculated. The "
        "model uses the pair only for a person over State Pension age in the data year "
        "whose BASIC or NEW type stays the same, and only in a year in which the "
        "model's own formulas give basic, new and additional State Pension: none is "
        "stored for the year or redefined or abolished by a reform; a dataset column "
        "for one turns the pair off in every year that holds it. A data-year reform "
        "that redefines a State Pension type or age rule or a variable it reads, or "
        "changes the State Pension age timetable's active structure, evaluated values "
        "or evaluation class in the data year, or changes the new State Pension's "
        "start on or before the data year, turns off the pair for everyone in the "
        "simulation. Redefinitions of person_id, person_weight or household_weight "
        "count only in simulations built from data where Core reads no non-derived "
        "months_since_last_birthday value for the data year on the simulation's "
        "branch. Data-year redefinitions of gender and months_since_last_birthday "
        "always count. Setting a data-year input through Simulation.set_input or the "
        "holder's set_input after the dataset loads for state_pension_type, is_SP_age, "
        "months_since_state_pension_age, state_pension_age, is_male, gender, age, "
        "date_of_birth or months_since_last_birthday also turns off the pair. "
        "The dataset's own columns can pin those variables and leave the pair "
        "in use if it fits. "
        "The first detected type or age cause disables the supplied split and is named "
        "in a StatePensionSplitIgnoredWarning once per simulation and data year for "
        "the reform reason. A component override in the calculation period takes "
        "precedence and has its own warning once per simulation and data year. "
        "The change from a baseline using the pair includes the gap "
        "between the two splits. "
        f"{SPLIT_REFORM_GUIDANCE} "
        'A bare year key such as "2026" sets fiscal year '
        "2026 only in a reform dict or parameter_changes, and applies from 1 January "
        "2026 on through Reform.from_dict. Build both inputs with the policyengine-uk "
        "version that reads them. Otherwise, and when neither part is supplied, the "
        "model assigns as much of the report as the full rate allows to this part. The "
        "pair describes a finite report in the data year only. Components use "
        "that pair even if a later year stores its own values. Reading this "
        "input directly in a projected year returns that year's stored value "
        "if present, otherwise the data-year input. filter_dataset and "
        "UKSingleYearDataset.from_simulation warn and omit the pair for another "
        "year. to_input_dataframe and UKSingleYearDataset.from_simulation "
        "also warn and omit it when a data-year type or age input is added or "
        "changed after loading. Equal writes and reforms alone keep the pair "
        "in the export. With the pair, subsample() retains the data-year "
        "birthday draw. Later years without a stored placement use the data-year "
        "placement even beyond the projection."
        "\n\nAn infeasible row raises an error naming the input, row and data year. "
        "An undetected change can come from an input in a dataset column, for "
        "example an is_SP_age column that contradicts the type rules. Drop both inputs "
        "to use the cap split. If the cause is a reform, another option is to date "
        "it from after the data year, for example 2026-01-01.2100-12-31 for 2024. "
        "An undetected change that leaves the pair feasible can still use it without "
        "a warning. For example, a previously NONE row with a zero flat share can "
        "move to BASIC or NEW and keep the whole report in the add-on. The "
        "whole report then follows September CPI in years when the split applies."
        "\n\nThe State Pension split cache-reset contract covers both split inputs, "
        "state_pension_reported, the type and age inputs listed above, basic_state_pension, "
        "new_state_pension and additional_state_pension. After a calculation, "
        "call simulation.reset_calculations() after any raw holder write "
        "(put_in_cache or the holder's own set_input) or raw deletion of any of "
        "these values, before calculating again. Simulation.delete_arrays() "
        "schedules a refresh for the next outermost calculation, as idle "
        "Simulation.set_input() does. Another calculation within the same call "
        "raises a cache-reset error. The model checks for a changed applicability "
        "decision when a formula checks the split. It can miss a raw write after "
        "all three components are cached, a write that leaves the decision the "
        "same, or a write that removes the last supplied split input."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = "/1"

    def formula(person, period, parameters):
        return state_pension_split_input(person, period, FLAT_SHARE)
