from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_employer_ni import (
    contributions_supplied,
    earnings_above_secondary_threshold,
    minimum_wage_cost,
    secondary_class_1,
    secondary_threshold,
)
from policyengine_uk.utils.supplied_inputs import supplied_for_firms


class firm_prior_year_secondary_class_1_liabilities(Variable):
    value_type = float
    entity = Firm
    label = "Firm secondary Class 1 liabilities in the previous tax year"
    documentation = (
        "Qualifying secondary Class 1 National Insurance liabilities of the "
        "firm and its connected companies or charities for the previous tax "
        "year, before the Employment Allowance. From 2020-21 to 2024-25 an "
        "employer with £100,000 or more could not claim the allowance. "
        "Supply it as an input where known: a reform then leaves it alone. "
        "Otherwise it is firm_employer_ni_before_allowance for the previous "
        "year, where that was supplied or the year's payroll was (earnings "
        "above the secondary threshold, or both paybill and headcount). "
        "Where neither was, it is an estimate, so that a reform of this "
        "year's rules alone does not move it: this year's supplied earnings "
        "above the secondary threshold at the previous year's rate; else "
        "this year's supplied firm_employer_ni_before_allowance, as given; "
        "else this year's paybill and headcount at the previous year's "
        "rate, secondary threshold and minimum wage. "
        "firm_prior_year_liabilities_estimated marks those firms. The "
        "estimate ignores growth in pay between the years. Neither "
        "calculation counts connected companies or charities. A dataset "
        "table for one year is projected to later ones, and those values "
        "count as supplied for them, but not for years before the table's. "
        "0 in years with no limit. The 2023-24 test takes 2022-23 at "
        "15.05%, the rate at 30 April as everywhere in the model "
        "(#1807), though it was 13.8% from 6 November 2022: on level pay, a "
        "firm with about £664,000 to £688,000 of earnings above the "
        "threshold is wrongly put over the limit unless it supplies its "
        "liabilities."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="National Insurance Contributions Act 2014 s.2(4B)-(4E), as at 6 April 2020",
            href="https://www.legislation.gov.uk/ukpga/2014/7/section/2/2020-04-06",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.national_insurance.employment_allowance
        if np.isinf(p.prior_year_liabilities_limit):
            # No limit, so nothing reads the liabilities, and the parameters
            # may not reach back to the previous year.
            return np.zeros(firm.count)
        last_year = period.last_year
        rules = parameters(last_year)
        # This year's payroll, under last year's rules.
        above_threshold = "firm_class_1_earnings_above_secondary_threshold"
        earnings_supplied = supplied_for_firms(firm, above_threshold, period)
        estimated_earnings = where(
            earnings_supplied,
            firm(above_threshold, period),
            earnings_above_secondary_threshold(
                firm,
                period,
                paybill=firm("firm_paybill", period)
                + minimum_wage_cost(firm, period, rules),
                threshold=secondary_threshold(rules),
            ),
        )
        contributions = "firm_employer_ni_before_allowance"
        estimate = where(
            supplied_for_firms(firm, contributions, period) & ~earnings_supplied,
            firm(contributions, period),
            secondary_class_1(
                firm, period, estimated_earnings, rules, last_year.start.year
            ),
        )
        supplied = contributions_supplied(firm, last_year)
        if not supplied.any():
            return estimate
        return where(supplied, firm(contributions, last_year), estimate)
