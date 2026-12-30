from policyengine_uk.model_api import *
from policyengine_uk.utils.parameters import uk_fiscal_year_period


class pension_credit_unclaimed_state_pension_income(Variable):
    label = "Unclaimed State Pension counted for Pension Credit"
    documentation = (
        "A claimant who has reached the qualifying age is treated as having "
        "any State Pension they have not claimed (State Pension Credit "
        "Regulations 2002 reg. 18(1)). Where a benefit in payment to them "
        "would be reduced by that pension under the overlapping benefit "
        "rules, the benefit comes off it (reg. 18(1CA)), so the two are not "
        "both counted. The benefits are those in "
        "gov.dwp.pension_credit.income.unclaimed_state_pension_overlaps. "
        "Use the pension under a lump sum election where available (reg. "
        "18(1B)), then disregard protected weeks after tax credit closure "
        "(reg. 18(5A), from 8 June 2024). Excludes occupational and "
        "personal pensions not taken (reg. 18(1D) and (2)). Nil in Northern "
        "Ireland, whose own regulations (SR 2003/28) have not been read on "
        "this point."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/18",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/16",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.pension_credit.income
        unclaimed = max_(person("unclaimed_state_pension", period), 0)
        election = person("pension_credit_lump_sum_pension", period)
        if np.any(election > 0):
            pension_type = person("state_pension_type", period)
            basic = pension_type == pension_type.possible_values.BASIC
            unclaimed = where(
                basic & (election > 0), min_(unclaimed, election), unclaimed
            )
        overlapping = add(person, period, p.unclaimed_state_pension_overlaps)
        old_enough = person("has_attained_state_pension_credit_qualifying_age", period)
        # SI 2002/1792 covers Great Britain only.
        country = person.household("country", period).decode_to_str()
        in_great_britain = country != "NORTHERN_IRELAND"
        counted = in_great_britain * old_enough * max_(unclaimed - overlapping, 0)
        weeks = person("pension_credit_protected_weeks", period)
        if not np.any(weeks > 0):
            return counted
        start = str(uk_fiscal_year_period(period.start.year).start)
        limit = parameters(start).gov.dwp.pension_credit.income.maximum_protected_weeks
        protected = min_(max_(weeks, 0), limit)
        return counted * ((WEEKS_IN_YEAR - protected) / WEEKS_IN_YEAR)
