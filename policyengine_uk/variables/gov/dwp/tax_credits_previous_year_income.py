from policyengine_uk.model_api import *


class tax_credits_previous_year_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Previous year's income for tax credits"
    documentation = (
        "The claimant's, or joint claimants' combined, income for the tax "
        "year before this one, counted as tax_credits_current_year_income "
        "counts this year's. It is not the whole family's income: leave out "
        "children. Enter it for the year of the award. The default, -1, means "
        "it is not known: the income test then reads the current year's "
        "income, as if income had not changed. A multi-year entry applies to "
        "each covered year except those with their own single-year entry."
    )
    definition_period = YEAR
    default_value = -1
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2002/21/section/7"

    def set_input(holder, period, array):
        # Stock dispatch would carry an intervening year's override forward.
        # Each award year instead has its own independent assessment.
        if period.unit != YEAR or period.size == 1:
            return holder._set(period, array, validate_nan=True)
        entered = holder.get_input_periods(holder.simulation.branch_name)
        for offset in range(period.size):
            year = period.start.period(YEAR).offset(offset)
            if year not in entered:
                holder._set(year, array, validate_nan=True)
