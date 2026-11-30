from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import data_year_cap_split


class state_pension_flat_share(Variable):
    label = "State Pension share of the full rate in the data year"
    documentation = (
        "Microcosm can supply the part of the reported State Pension linked "
        "to the full rate, as a share of the legislated full rate for the "
        "person's data-year pension type. Exclude the age addition. Supply it "
        "with state_pension_addon_weekly_base for the data year itself; the "
        "model ignores either part supplied for another year. It uses the "
        "pair only for a person over State Pension age in the data year whose "
        "BASIC or NEW type stays the same, and only in a year in which the "
        "model's own formulas give basic, new and additional State Pension: "
        "none is stored for the year or redefined or abolished by a reform; a dataset column for one turns the pair off in every year that holds it. A reform in "
        "force in the data year that changes how State Pension age or type is "
        "set turns the pair off in the reformed simulation only, with a StatePensionSplitIgnoredWarning, so its "
        "change from the baseline also holds the gap between the pair and the "
        "cap split: start such a reform after the data year. A value given with no dates is in force from 2023 in a reform dict, and from 2000 through Reform.from_dict or parameter_changes: to keep the pair, give such a reform a date range that starts after the data year, such as 2025-01-01.2100-12-31 for a 2024 data year (a bare year key sets one fiscal year only). Build both inputs with the policyengine-uk version that reads them. Otherwise, and "
        "when neither part is supplied, the model assigns as much of the "
        "report as the full rate allows to this part. The data year is the first year of the "
        "dataset, so the pair holds only in a dataset whose first year is the "
        "year it was built for: in a later year saved as a dataset of its "
        "own, it need not add up to that year's report, and the model then "
        "raises an error."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = "/1"

    def formula(person, period, parameters):
        return data_year_cap_split(person, period)[0]
