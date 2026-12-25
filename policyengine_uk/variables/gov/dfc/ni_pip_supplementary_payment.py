import numpy as np

from policyengine_uk.model_api import *


class ni_pip_supplementary_payment(Variable):
    value_type = float
    entity = Person
    label = "Northern Ireland PIP supplementary payment"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Part 3 payment for a lower PIP award after transfer from DLA, including "
        "after a successful appeal. Uses the PIP award at reassessment when "
        "provided. The annual model cannot track regulation 12 revisions, including "
        "the protection against recalculation when PIP falls. Regulation 22 "
        "disregards the payment for social security benefits."
    )
    reference = (
        "https://www.legislation.gov.uk/nisr/2016/250/part/3",
        "https://www.legislation.gov.uk/nisr/2016/250/regulation/22",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dfc.pip_supplementary_payment
        country = person.household("country", period)
        in_ni = country == country.possible_values.NORTHERN_IRELAND
        weeks = np.clip(
            person("ni_pip_supplementary_payment_weeks", period), 0, p.maximum_weeks
        )
        # A year contains at most 53 weekly award dates across both tax years.
        previous = person("ni_pip_supplementary_payment_weeks", period.last_year)
        weeks = min_(weeks, 53 - np.clip(previous, 0, 53))
        # Recover whole weekly pennies before comparing or truncating the loss.
        dla = np.rint(person("pre_transfer_dla_weekly", period) * 100)
        award = person("pip_at_reassessment_weekly", period)
        current_pence = person("pip", period) * 100 / WEEKS_IN_YEAR
        pip = np.rint(where(award == -1, current_pence, award * 100))
        loss = dla - pip
        eligible = in_ni & (pip > 0) & (loss >= p.minimum_loss * 100)
        weekly_pence = np.floor(loss * p.rate)
        return where(eligible, weekly_pence * weeks / 100, 0)
