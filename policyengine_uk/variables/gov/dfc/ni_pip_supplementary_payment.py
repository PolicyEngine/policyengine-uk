import numpy as np

from policyengine_uk.model_api import *

# The scheme began on 20 July 2016, in the tax year 2016-17.
FIRST_YEAR = 2016
# One year holds 52 weeks and one or two days, so at most 53 weekly award dates.
WEEKLY_DATES_IN_ONE_YEAR = 53


class ni_pip_supplementary_payment(Variable):
    value_type = float
    entity = Person
    label = "Northern Ireland PIP supplementary payment"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Part 3 payment for a lower PIP award after transfer from DLA, including "
        "after a successful appeal. Uses the PIP award at reassessment when "
        "provided. Weeks count only in the tax years they are entered for. The "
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
        # Recover whole weekly pennies before comparing or truncating the loss.
        dla = np.rint(person("pre_transfer_dla_weekly", period) * 100)
        award = person("pip_at_reassessment_weekly", period)
        current_pence = person("pip", period) * 100 / WEEKS_IN_YEAR
        pip = np.rint(where(award == -1, current_pence, award * 100))
        loss = dla - pip
        eligible = in_ni & (pip > 0) & (loss >= p.minimum_loss * 100)
        weekly_pence = np.floor(loss * p.rate)
        return where(eligible, weekly_pence * weeks / 100, 0)
