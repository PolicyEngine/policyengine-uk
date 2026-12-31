from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def saved_scottish_receipt(person, period):
    """Only an entry for 2018-19 itself can identify a saved claim."""
    reported = person("ssmg_reported", period)
    if is_supplied_input(person, "ssmg_reported", period, reported):
        return reported
    return np.zeros_like(reported)


def first_delivery(person, period):
    """Children covered by a saved Scottish claim if the family had a birth."""
    birth = birth_day(person, period)
    year = period.start.year
    in_year = (
        person("best_start_responsible_for_child", period)
        & (birth >= year * 10000 + 406)
        & (birth < (year + 1) * 10000 + 406)
    )
    months = (birth // 10000 - 1970) * 12 + birth // 100 % 100 - 1
    first_day = months.astype("datetime64[M]").astype("datetime64[D]")
    days = first_day.astype(np.int64) + birth % 100 - 1
    first = person.benunit.min(where(in_year, days, np.inf))
    elapsed = days - first
    multiple = person("child_limit_multiple_birth_exception", period)
    # Regulation 5A groups births by pregnancy. Allow delayed multiples
    # up to 140 days apart, too short for a second pregnancy to term.
    return in_year & ((elapsed == 0) | (multiple & (elapsed <= 140)))


class ssmg_reported(Variable):
    label = "Sure Start Maternity Grant (reported)"
    documentation = (
        "Sure Start Maternity Grant received in the year. "
        "In a simulation of a household situation, it applies only to the "
        "year it is entered for. Enter it again for a later year it is also "
        "paid in. In a dataset it carries into later years, where this year's "
        "recipients stand for each later year's. "
        "For Scotland in 2018-19 only that year's entry counts, so enter the "
        "Sure Start amount for a claim made before 10 December 2018 and leave "
        "it blank for a later claim or a Best Start Grant."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
