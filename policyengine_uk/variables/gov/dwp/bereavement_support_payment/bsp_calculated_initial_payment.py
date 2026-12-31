from policyengine_uk.model_api import *
from policyengine_uk.utils.unrelated_inputs import periods_told_of


def bsp_input_periods(person, name):
    """Return genuinely supplied periods, excluding calculated holder caches."""
    periods = person.get_holder(name).get_input_periods(person.simulation.branch_name)
    return periods_told_of(person, name, periods)


def bsp_supplied_array_at_or_before(person, name, period):
    """Read the latest applicable genuine input, never a calculated cache."""
    supplied_periods = [
        supplied_period
        for supplied_period in bsp_input_periods(person, name)
        if supplied_period.start <= period.start
    ]
    if not supplied_periods:
        return None
    supplied_period = max(supplied_periods, key=lambda item: item.start)
    return person.get_holder(name).get_array(
        supplied_period, person.simulation.branch_name
    )


def bsp_initial_payment_in_award(person, period):
    """The part of ``bsp`` known to be the payment for the first month.

    ``bsp`` adds the calculated award to the reported one, and only for a person
    who opts in. The calculated award or the total can also be entered directly.
    So this is never more than what each holds beyond the other payments we know
    of: the monthly payments, and the reported award in the total.
    """
    monthly = person("bsp_calculated_monthly_payments", period)
    in_award = person("bsp_calculated", period) - monthly
    in_total = person("bsp", period) - person("bsp_reported", period) - monthly
    initial = min_(
        person("bsp_calculated_initial_payment", period), min_(in_award, in_total)
    )
    return person("bsp_add_calculated_award", period) * max_(initial, 0)


class bsp_calculated_initial_payment(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    default_value = 0
    quantity_type = FLOW
    unit = GBP
    label = "BSP calculated initial payment"
    documentation = "Source-parametrised initial award only at its fixed actual receipt year and known category; no recurring initial payment."
    reference = (
        "https://www.gov.uk/bereavement-support-payment/what-youll-get",
        "https://www.nidirect.gov.uk/articles/bereavement-support-payment",
        "https://www.legislation.gov.uk/uksi/2017/410/regulation/3",
    )

    def formula_2017_01_01(person, period, parameters):
        paid_year = bsp_supplied_array_at_or_before(
            person, "bsp_initial_payment_year", period
        )
        rate = bsp_supplied_array_at_or_before(
            person, "bsp_initial_payment_rate", period
        )
        if paid_year is None or rate is None:
            return person.empty_array()
        p = parameters(period).gov.dwp.bsp
        categories = rate.possible_values
        amount = select(
            [rate == categories.STANDARD, rate == categories.HIGHER],
            [p.standard_initial_payment, p.higher_initial_payment],
            default=0,
        )
        return (paid_year == period.start.year) * amount
