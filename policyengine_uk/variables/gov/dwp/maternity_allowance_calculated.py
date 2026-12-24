from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class maternity_allowance_calculated(Variable):
    value_type = float
    entity = Person
    label = "Maternity Allowance worked out from entered facts"
    documentation = (
        "The weekly rate times the weeks payable in the year. An employee "
        "gets 90% of average weekly earnings, up to the standard rate, if "
        "they average at least £30. A self-employed woman gets the standard "
        "rate with 13 weeks of Class 2 contributions and 90% of £30 with "
        "none. A woman who worked unpaid in the business of a self-employed "
        "spouse or civil partner gets 90% of £30 for up to 14 weeks. Each "
        "needs 26 weeks of that work. The model does not test pregnancy, the "
        "claim or Statutory Maternity Pay: the weeks entered must allow for "
        "them."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "maternity_allowance_use_assessed_award"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/35",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/35A",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/35B",
        "https://www.legislation.gov.uk/uksi/2000/688",
    )

    # The rates start in April 2015.
    def formula_2015_01_01(person, period, parameters):
        # The engine carries an input into later years that have none, and one
        # pregnancy's weeks are paid once, so pay only this year's own weeks.
        weeks = person("maternity_allowance_assessed_payable_weeks", period)
        if not is_supplied_input(
            person, "maternity_allowance_assessed_payable_weeks", period, weeks
        ):
            return person.empty_array()
        p = parameters(period).gov.dwp.maternity_allowance
        basis = person("maternity_allowance_assessed_basis", period)
        bases = basis.possible_values
        earnings = person(
            "maternity_allowance_assessed_average_weekly_earnings", period
        )
        # Sections 35(1)(c) and 35A(1).
        rate_on_earnings = where(
            earnings >= p.earnings_threshold,
            min_(p.earnings_replacement_rate * earnings, p.standard_rate),
            0,
        )
        # Section 35B(3), and section 35A(5)(c)(ii) with no contributions.
        rate_on_threshold = p.earnings_replacement_rate * p.earnings_threshold
        weekly_rate = select(
            [
                basis == bases.AVERAGE_EARNINGS,
                # Section 35A(5A) and (5B).
                basis == bases.SELF_EMPLOYED_CLASS_2,
                basis == bases.SELF_EMPLOYED_NO_CLASS_2,
                basis == bases.PARTNERS_BUSINESS,
            ],
            [
                rate_on_earnings,
                p.standard_rate,
                min_(rate_on_threshold, p.standard_rate),
                rate_on_threshold,
            ],
            default=0,
        )
        maximum_weeks = where(
            basis == bases.PARTNERS_BUSINESS,
            p.partners_business_maximum_weeks,
            p.maximum_weeks,
        )
        worked_enough = (
            person("maternity_allowance_assessed_weeks_in_work", period)
            >= p.minimum_weeks_in_work
        )
        return worked_enough * weekly_rate * clip(weeks, 0, maximum_weeks)
