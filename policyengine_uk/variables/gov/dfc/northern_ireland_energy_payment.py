from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_by
from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_income_reduction import (
    awards_by_assessment_period,
)

# The week of 13 December falls in the ninth of the assessment periods that run
# from the 6th of a month to the 5th of the next, starting in April.
DECEMBER = 8


def on_universal_credit_in_december(benunit, period, parameters):
    """Whether Universal Credit is paid for the assessment period with the week
    of 13 December, where the model works out the award by period. An award that
    the user enters, or one of a year without periods, counts for the year."""
    paid = benunit("universal_credit", period) > 0
    if supplied_by(benunit, "universal_credit", period):
        return paid
    awards = awards_by_assessment_period(benunit, period, parameters)
    return paid if awards is None else paid & (awards[DECEMBER] > 0)


class northern_ireland_energy_payment(Variable):
    value_type = float
    entity = BenUnit
    label = "Northern Ireland Energy Payment"
    documentation = (
        "The single payment of £200 that Northern Ireland made in March 2022 "
        "to people receiving income-related Employment and Support Allowance, "
        "Income Support, income-based Jobseeker's Allowance, Pension Credit "
        "or Universal Credit in the week of 13 December 2021. The model tests "
        "Universal Credit in the assessment period with that week, and the "
        "other benefits over 2021-22. It pays each benefit unit "
        "once: the regulations pay a person in receipt and don't say whether "
        "joint claimants of Universal Credit get one payment or two. It "
        "doesn't leave out people in care homes, whom the regulations "
        "exclude."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/nisr/2022/28/schedule/made",
        "https://www.legislation.gov.uk/nisr/2022/88/made",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dfc.energy_payment
        if p.amount == 0:
            return benunit.empty_array()
        country = benunit.household("country", period)
        in_northern_ireland = country == country.possible_values.NORTHERN_IRELAND
        others = [name for name in p.qualifying_benefits if name != "universal_credit"]
        on_qualifying_benefit = add(benunit, period, others) > 0
        if "universal_credit" in p.qualifying_benefits:
            on_qualifying_benefit |= on_universal_credit_in_december(
                benunit, period, parameters
            )
        return p.amount * (in_northern_ireland & on_qualifying_benefit)
