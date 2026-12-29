from decimal import Decimal

import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.unrelated_inputs import periods_told_of

# The scheme began on 20 July 2016, in the tax year 2016-17.
FIRST_YEAR = 2016
# One year holds 52 weeks and one or two days, so at most 53 weekly award dates.
WEEKLY_DATES_IN_ONE_YEAR = 53


def latest_award(person, name, period, missing):
    """Keep each person's last entry when another person transfers later."""
    periods = person.get_holder(name).get_input_periods(person.simulation.branch_name)
    award = person.empty_array()
    for year in sorted(
        periods_told_of(person, name, periods), key=lambda year: year.start
    ):
        if year.start <= period.start:
            entered = person(name, year)
            award = where(entered == missing, award, entered)
    return award


class ni_pip_supplementary_payment(Variable):
    value_type = float
    entity = Person
    label = "Northern Ireland PIP supplementary payment"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Part 3 payment for a lower PIP award after transfer from DLA, including "
        "after a successful appeal. Requires the original weekly PIP "
        "award at reassessment. Weeks count only in the tax years they are entered for. The "
        "payment lasts one year, so it covers at most 53 weekly award dates in "
        "two tax years in a row. The annual model cannot track regulation 12 "
        "revisions, including the protection against recalculation when PIP "
        "falls. Regulation 22 disregards the payment for social security benefits."
    )
    reference = (
        "https://www.legislation.gov.uk/nisr/2016/250/part/3",
        "https://www.legislation.gov.uk/nisr/2016/250/regulation/22",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dfc.pip_supplementary_payment
        country = person.household("country", period)
        in_ni = country == country.possible_values.NORTHERN_IRELAND

        def weeks_in(year):
            # The weeks entered for the year, up to the most it can hold.
            maximum = parameters(year).gov.dfc.pip_supplementary_payment.maximum_weeks
            return np.clip(
                person("ni_pip_supplementary_payment_weeks", year), 0, maximum
            )

        weeks = weeks_in(period)
        if weeks.any():
            # Regulation 11(3)(a) ends the payment one year after it starts. The
            # year before uses up part of that year. A payment with weeks in any
            # tax year before that one has already ended.
            weeks = min_(weeks, WEEKLY_DATES_IN_ONE_YEAR - weeks_in(period.last_year))
            for years_back in range(2, period.start.year - FIRST_YEAR + 1):
                earlier = weeks_in(period.offset(-years_back, "year"))
                weeks = where(earlier > 0, 0, weeks)
        # DLA defaults to zero. For PIP, zero is an explicit nil award.
        dla = latest_award(person, "pre_transfer_dla_weekly", period, missing=0)
        pip = latest_award(person, "pip_at_reassessment_weekly", period, missing=-1)
        # Recover the decimal amounts from Core's float32 inputs. Rounding
        # either award to pennies can turn a £9.996 loss into £10. Only
        # truncate after applying the rate (regulations 8 and 10).
        candidates = in_ni & (weeks > 0) & (pip > 0) & (dla > pip)
        awards = zip(
            dla[candidates].astype(np.float32), pip[candidates].astype(np.float32)
        )
        loss = np.zeros_like(dla, dtype=float)
        loss[candidates] = np.fromiter(
            ((Decimal(str(d)) - Decimal(str(a))) * 100 for d, a in awards),
            dtype=float,
        )
        eligible = candidates & (loss >= p.minimum_loss * 100)
        weekly_pence = np.floor(loss * p.rate)
        return where(eligible, weekly_pence * weeks / 100, 0)
