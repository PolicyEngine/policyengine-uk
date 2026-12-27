from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_employer_ni import (
    minimum_wage_cost,
    primary_main_rate,
    primary_threshold,
    prior_year_secondary_class_1,
)
from policyengine_uk.utils.statutory_payments import previous_year_has_parameters


class firm_prior_year_class_1_contributions(Variable):
    value_type = float
    entity = Firm
    label = "Firm primary and secondary Class 1 contributions in the previous tax year"
    documentation = (
        "Primary and secondary Class 1 National Insurance contributions the "
        "firm had to pay for the previous tax year, before the Employment "
        "Allowance and any other deduction: the figure the small employers' "
        "relief test for statutory family pay compares with the small employer contributions threshold. Supply "
        "it as an input where known. Otherwise the secondary part is that "
        "year's supplied contributions or payroll where given, else this "
        "year's payroll at the previous year's rules, as in "
        "firm_prior_year_secondary_class_1_liabilities but in every year. "
        "The primary part is the main primary rate of the previous year on "
        "this year's paybill (plus any pay needed to meet that year's "
        "minimum wage) above firm_employees times that year's annual primary "
        "threshold. The estimate takes this year's payroll at last year's "
        "rules, so pay growth is ignored. The primary estimate treats every "
        "employee as paid the average, ignores the upper earnings limit "
        "(which overstates it) and ignores staff paid below the primary "
        "threshold (which understates it). The previous year's rates and "
        "thresholds are those at 30 April of that year, as everywhere in the "
        "model (#1807). For 2022-23 that is a primary rate of 13.25% above "
        "£9,880 and a secondary rate of 15.05% for the whole year, although "
        "the primary threshold rose to £12,570 from 6 July 2022 and the "
        "rates fell to 12% and 13.8% from 6 November 2022. For 2023-24 it is "
        "a primary rate of 12%, although 10% applied from 6 January 2024. So "
        "the estimate is too high in model years 2023 and 2024, and a firm "
        "whose true contributions were a little under the limit is wrongly "
        "treated as not small unless it supplies the contributions or "
        "firm_is_small_employer_for_statutory_pay. The test is on the "
        "employer's own contributions; unlike the Employment Allowance, the "
        "regulations do not add connected employers together. The law tests "
        "the tax year before the one holding each "
        "payment's qualifying week, which for a long maternity pay period "
        "can be two years back; the model uses the previous tax year for "
        "every payment. Supply the contributions, or "
        "firm_is_small_employer_for_statutory_pay, where they are known. "
        "The estimate needs the previous year's parameters, which start in "
        "2015, so 2016 is the first year it is made. In 2015 it is 0 where "
        "not supplied, and "
        "firm_is_small_employer_for_statutory_pay does not count that 0 as "
        "evidence that the firm is small."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.167(8)",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/167/2025-04-06",
        ),
        dict(
            title="The Statutory Maternity Pay (Compensation of Employers) and Miscellaneous Amendment Regulations 1994 (SI 1994/1882) reg 1(4)",
            href="https://www.legislation.gov.uk/uksi/1994/1882/regulation/1",
        ),
        dict(
            title="The Statutory Maternity Pay (Compensation of Employers) and Miscellaneous Amendment Regulations 1994 (SI 1994/1882) reg 2",
            href="https://www.legislation.gov.uk/uksi/1994/1882/regulation/2",
        ),
    ]

    def formula(firm, period, parameters):
        if not previous_year_has_parameters(period):
            return np.zeros(firm.count)
        rules = parameters(period.last_year)
        secondary = prior_year_secondary_class_1(firm, period, parameters)
        paybill = firm("firm_paybill", period) + minimum_wage_cost(firm, period, rules)
        # Headcounts are int32; cast before multiplying by the threshold so
        # large employers do not overflow.
        employees = firm("firm_employees", period).astype(float)
        primary = primary_main_rate(rules) * max_(
            paybill - employees * primary_threshold(rules), 0
        )
        return secondary + primary
