import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class widowed_parents_allowance_calculated(Variable):
    value_type = float
    entity = Person
    label = "Widowed Parent's Allowance worked out from entered facts"
    documentation = (
        "The weekly rate, cut in line with the partner's contributions, plus "
        "any additional pension, times the weeks payable in the year. The "
        "partner must have died before 6 April 2017. A woman whose husband "
        "died before 9 April 2001 gets Widowed Mother's Allowance instead, so "
        "gets nothing here (the model takes a person with no gender entered "
        "as a man). Weeks before the death don't count, nor do weeks before "
        "30 August 2018 for a survivor who was not married to the partner or "
        "their civil partner."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "widowed_parents_allowance_use_assessed_award"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/39A",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/39C",
        "https://www.legislation.gov.uk/uksi/1979/642/regulation/6",
        "https://www.legislation.gov.uk/uksi/2010/2818/regulation/3",
        "https://www.legislation.gov.uk/uksi/2023/134/article/5",
    )

    # The rates start in April 2015.
    def formula_2015_01_01(person, period, parameters):
        # The engine carries an input into later years that have none. The
        # child may have grown up by then, so pay only this year's own weeks.
        weeks = person("widowed_parents_allowance_assessed_payable_weeks", period)
        if not is_supplied_input(
            person, "widowed_parents_allowance_assessed_payable_weeks", period, weeks
        ):
            return person.empty_array()
        p = parameters(period).gov.dwp.wpa
        death = person("widowed_parents_allowance_assessed_partner_death_date", period)
        unmarried = person(
            "widowed_parents_allowance_assessed_partner_unmarried", period
        )
        gender = person("gender", period)
        # Section 39A(1)(a) and (1A).
        covered_death = death < np.datetime64(date(*p.bereavement_end_date))
        husband_died_too_early = (
            (gender == gender.possible_values.FEMALE)
            & ~unmarried
            & (death < np.datetime64(date(*p.husband_bereavement_start_date)))
        )
        # Whole weeks from the first possible day to the end of the tax year.
        unmarried_start = np.datetime64(date(*p.unmarried_partner_start_date))
        first_day = where(unmarried, np.maximum(death, unmarried_start), death)
        next_tax_year = np.datetime64(f"{period.start.year + 1}-04-06")
        weeks_open = (next_tax_year - first_day) // np.timedelta64(7, "D")
        payable_weeks = clip(weeks, 0, clip(weeks_open, 0, WEEKS_IN_YEAR))
        # SI 1979/642 reg. 6(1) to (3): under 25%, only the additional pension.
        share = min_(
            person("widowed_parents_allowance_assessed_contribution_share", period), 1
        )
        basic = where(share >= p.minimum_contribution_share, share * p.rate, 0)
        additional_pension = max_(
            person(
                "widowed_parents_allowance_assessed_weekly_additional_pension", period
            ),
            0,
        )
        conditions_met = person(
            "widowed_parents_allowance_assessed_conditions_met", period
        )
        return (
            conditions_met
            * covered_death
            * ~husband_died_too_early
            * (basic + additional_pension)
            * payable_weeks
        )
