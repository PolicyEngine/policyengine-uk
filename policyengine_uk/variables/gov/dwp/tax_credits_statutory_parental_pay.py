from policyengine_uk.model_api import *
import numpy as np
from policyengine_core.simulations.simulation import _uprating_index_value

WEEKS_NOT_ENTERED = -1


def index_growth(system, payment, source, period):
    """The factor by which the model carries ``payment`` from one year to another."""
    index_name = system.get_variable(payment).uprating
    if index_name is None:
        return 1
    index = system.parameters.get_child(index_name)
    before = _uprating_index_value(index, source.start)
    now = _uprating_index_value(index, period.start)
    return now / before if before and now is not None else 1


def weeks_entered(person, payment, period):
    """Each person's weeks of ``payment``, or -1 where no entry applies.

    Weeks entered for a year count for that year. They count for a later year
    only while the person's pay is still the pay of the year they were entered
    for, which the model carries forward with the payment's index. New pay has
    weeks of its own. When one person has an entry for a year, everyone with
    none is stored as -1 for it, so -1 leaves an earlier entry in place.
    """
    simulation = person.simulation
    weeks_variable = f"{payment}_weeks"
    entry_years = {
        entry.start.year
        for entry in person.get_holder(weeks_variable).get_input_periods(
            simulation.branch_name
        )
        if entry.start <= period.start
    }
    pay = person(payment, period)
    weeks = np.full(person.count, WEEKS_NOT_ENTERED, dtype=float)
    for year in sorted(entry_years):
        entry_year = period.offset(year - period.start.year)
        entered = person(weeks_variable, entry_year)
        carried_pay = person(payment, entry_year) * index_growth(
            simulation.tax_benefit_system, payment, entry_year, period
        )
        same_pay = np.isclose(pay, carried_pay, rtol=1e-6, atol=0.01)
        weeks = where(entered >= 0, where(same_pay, entered, WEEKS_NOT_ENTERED), weeks)
    return weeks


class tax_credits_statutory_parental_pay(Variable):
    value_type = float
    entity = Person
    label = "Statutory maternity and paternity pay counted for tax credits"
    documentation = (
        "The amount by which statutory maternity pay and statutory paternity "
        "pay each exceed £100 a week, over the weeks they were paid. It is an "
        "estimate unless the weeks are entered, as "
        "statutory_maternity_pay_weeks and statutory_paternity_pay_weeks. "
        "Without them, it assumes that every week was at the flat "
        "rate, up to the most weeks one birth allows. That counts too much "
        "pay where the weekly amount was below the flat rate: about £1,550 "
        "for 39 weeks at £110.70 in 2024-25. It counts too little where only "
        "some of the leave falls in the year and includes the first six weeks "
        "at 90% of earnings: about £1,160 for six weeks at £540. Weeks "
        "entered for one year count for a later year only while the pay is "
        "carried forward from the same year. The model "
        "holds a year's pay, so it compares the average week with £100. It "
        "has no adoption, shared parental or parental bereavement pay, which "
        "the regulation treats the same way."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/2006/regulation/4"

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.tax_credits.means_test.statutory_parental_pay
        counted = 0
        for payment, most_weeks in [
            ("statutory_maternity_pay", p.maximum_weeks.maternity),
            ("statutory_paternity_pay", p.maximum_weeks.paternity),
        ]:
            pay = max_(person(payment, period), 0)
            entered = weeks_entered(person, payment, period)
            # A reform could set the flat rate to nil.
            estimated = min_(pay / max_(p.weekly_rate, 0.01), most_weeks)
            weeks = where(entered >= 0, entered, estimated)
            counted += max_(pay - weeks * p.weekly_disregard, 0)
        return counted
