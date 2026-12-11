from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_employer_ni import (
    earnings_above_secondary_threshold,
    minimum_wage_cost,
    payroll_supplied,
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
        "Otherwise, where the previous year's payroll was supplied (earnings "
        "above the secondary threshold, or both paybill and headcount), it "
        "is firm_employer_ni_before_allowance for that year. Where it was "
        "not, it is an estimate: this year's payroll at the previous year's "
        "rate, secondary threshold and minimum wage, so a reform of this "
        "year's alone does not move it. "
        "firm_prior_year_liabilities_estimated marks those firms. The "
        "estimate ignores growth in pay between the years. Neither "
        "calculation counts connected companies or charities. A dataset "
        "table projected from an earlier year counts as supplied only for "
        "the years it gives. 0 in years with no limit."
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
        estimated_earnings = where(
            supplied_for_firms(
                firm, "firm_class_1_earnings_above_secondary_threshold", period
            ),
            firm("firm_class_1_earnings_above_secondary_threshold", period),
            earnings_above_secondary_threshold(
                firm,
                period,
                paybill=firm("firm_paybill", period)
                + minimum_wage_cost(firm, period, rules),
                threshold=secondary_threshold(rules),
            ),
        )
        estimate = secondary_class_1(firm, period, estimated_earnings, rules)
        supplied = payroll_supplied(firm, last_year)
        if not supplied.any():
            return estimate
        return where(
            supplied, firm("firm_employer_ni_before_allowance", last_year), estimate
        )
