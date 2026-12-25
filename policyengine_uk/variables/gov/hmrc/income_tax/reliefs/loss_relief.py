import warnings

from policyengine_core.errors import ParameterNotFoundError

from policyengine_uk.model_api import *
from policyengine_uk.utils.pensions import trading_profits_before_losses
from policyengine_uk.utils.supplied_inputs import supplied_input, supplied_input_periods

# The model's parameters are incomplete for the years before this one.
FIRST_COMPLETE_YEAR = 2015


def first_year_of_history(person, period):
    """The first year whose balance this year's opening balance depends on.

    A supplied opening balance replaces everything before it, so the history
    starts at the latest one. Otherwise it starts at the first supplied loss.
    """
    resets = [
        supplied.start.year
        for supplied in supplied_input_periods(person, "loss_relief")
        if supplied.start.year < period.start.year
    ]
    if resets:
        return max(resets)
    for supplied in supplied_input_periods(person, "trading_loss"):
        if supplied.start.year >= period.start.year:
            break
        if (supplied_input(person, "trading_loss", supplied) > 0).any():
            return supplied.start.year
    return None


def warn_of_missing_parameters(year, consequence):
    """Say what a year before the model's parameters are complete leaves out.

    Benefit formulas read earlier years, so an old loss must not stop them.
    """
    warnings.warn(
        f"The model cannot work out {year}, so it {consequence}. Supply "
        f"loss_relief for {FIRST_COMPLETE_YEAR} to give the right balance.",
        stacklevel=3,
    )


def balance_after(person, period, parameters):
    """What is left of the losses at the end of the year."""
    year = period.start.year
    balance = max_(0, person("loss_relief", period))
    if balance.any():
        try:
            profits = trading_profits_before_losses(
                person, period, parameters(period).gov.hmrc
            )
        except ParameterNotFoundError:
            if year >= FIRST_COMPLETE_YEAR:
                raise
            # Profits before deductions are the most that a loss can have been
            # set against, so no part of one is relieved twice.
            profits = max_(0, person("self_employment_income", period))
            if ((balance > 0) & (profits > 0)).any():
                warn_of_missing_parameters(
                    year,
                    "sets earlier trading losses against that year's profits "
                    "before any deductions",
                )
        balance = balance - min_(balance, profits)

    current_loss = supplied_input(person, "trading_loss", period)
    if current_loss is None or not (current_loss > 0).any():
        return balance
    try:
        eligible_loss = where(
            person("uses_trading_allowance", period),
            0,
            max_(0, current_loss),
        )
        used_against_general_income = person(
            "trade_loss_relief_against_general_income", period
        )
    except ParameterNotFoundError:
        if year >= FIRST_COMPLETE_YEAR:
            raise
        warn_of_missing_parameters(
            year, "does not carry forward a trading loss made in that year"
        )
        return balance
    return balance + max_(0, eligible_loss - used_against_general_income)


class loss_relief(Variable):
    value_type = float
    entity = Person
    label = "Unrelieved trade losses at the start of the year"
    reference = [
        dict(
            title="Income Tax Act 2007 s. 83",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/83",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 783AF",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/783AF",
        ),
    ]
    documentation = (
        "Opening unrelieved losses available against profits of the same "
        "continuing trade, or a caller-preassessed eligible trade pool "
        "(ITA 2007 ss.83-84). The model assumes a carry-forward claim and "
        "tracks supplied-year losses after actual general-income relief and "
        "prior losses absorbed by trading profits. This stock can exceed "
        "this year's deduction, which cannot reduce trading profits below "
        "zero or reduce other income. An explicit input, including zero, "
        "overrides the opening stock for that year and reconciles external "
        "relief or earlier history. Give it for every person in the "
        "simulation or for none: a person left out reads as zero, and a "
        "household description that would drop someone's earlier loss that "
        "way is refused. The model's parameters for the years before "
        "2015 are incomplete, so a loss from then is usually left out, with a "
        "warning, unless its balance is supplied for 2015. Profits from then "
        "still use up an older balance. Class 4 tracks a separate loss balance."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK

    def formula(person, period, parameters):
        holder = person.get_holder("loss_relief")
        branch = person.simulation.branch_name

        def is_worked_out(year):
            return holder.get_array(year, branch) is not None

        previous = period.offset(-1, "year")
        if not is_worked_out(previous):
            first = first_year_of_history(person, period)
            if first is None:
                return person.empty_array()
            # Work out each year's opening balance in order, from the latest
            # one known, so that the engine never recurses through many years.
            # Each year then finds the one before it, and needs no search.
            year = previous
            while year.start.year > first and not is_worked_out(year):
                year = year.offset(-1, "year")
            while year.start.year < previous.start.year:
                person("loss_relief", year)
                year = year.offset(1, "year")
        return balance_after(person, previous, parameters)
