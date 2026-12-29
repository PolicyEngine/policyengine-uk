from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import increase_in_payment


class state_pension_reported(Variable):
    value_type = float
    entity = Person
    label = "Reported income from the State Pension"
    documentation = (
        "The State Pension a survey reports, as an annual amount: the weekly "
        "amount times 52. basic_state_pension, new_state_pension and "
        "additional_state_pension take it less any age addition and declared "
        "deferral increase and divide it by 52. "
        "They split the weekly amount at the data year's legislated full rate "
        "for the type the person has in the simulated year, so a dataset must "
        "annualise weekly amounts at 52 weeks. At 365.25 / 7, a full-rate "
        "pensioner reads 0.34% above the full rate and gets the excess as "
        "additional State Pension or a protected payment. The data year is "
        "the year the report was observed: the dataset's first year, or the "
        "simulated year in a simulation without a dataset. A dataset can "
        "supply state_pension_flat_share, state_pension_addon_weekly_base "
        "and state_pension_split_type for that year. See state_pension_flat_share "
        "for how the model checks the split against each person's type and report. "
        "Use weeks only with a pension before the increase. For a total in "
        "payment, enter the annual increase it contains, including zero if "
        "none is due. This overrides weeks from that year onwards. For "
        "£15,600 in 2026 including £1,560, enter £1,560 as "
        "state_pension_increase_in_payment even if 108 weeks are recorded. "
        "After £11,973 and 108 weeks in 2025, report £14,038.96 in 2026 "
        "with £1,491.36 already included if the rest is £12,547.60."
    )
    definition_period = YEAR
    unit = GBP

    def formula_2011(person, period, parameters):
        report = person("state_pension_reported", period.last_year)
        # A carried total contains last year's increase. Only that part
        # grows with prices. A fresh total bypasses this formula.
        previous = increase_in_payment(person, period.last_year, parameters)
        if not np.any(previous > 0):
            return report
        rise = parameters(
            period
        ).gov.economic_assumptions.yoy_growth.september_cpi_uprating
        return report + max_(0, min_(report, previous)) * rise
