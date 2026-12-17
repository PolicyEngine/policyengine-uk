from policyengine_uk.model_api import *


class firm_statutory_payments_recovered(Variable):
    value_type = float
    entity = Firm
    label = "Firm statutory payments recovered from HMRC"
    documentation = (
        "Statutory family pay the firm recovers from HMRC, by deduction from "
        "its payments of contributions and tax: the standard share (recovery.standard_rate) of "
        "firm_statutory_family_pay, or for a small employer "
        "(firm_is_small_employer_for_statutory_pay) the full amount plus the "
        "compensation rate for the employer's National Insurance on the pay. "
        "Statutory sick pay is not recovered: none can be since 6 April "
        "2014 (SI 2014/897), apart from the coronavirus rebate of 2020 to "
        "2022, which is not modelled. 0 for every firm when no firm "
        "has family pay, without reading the small employer test, which "
        "needs the previous year's parameters."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.167",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/167/2025-04-06",
        ),
        dict(
            title="Employment Act 2002 s.7",
            href="https://www.legislation.gov.uk/ukpga/2002/22/section/7",
        ),
        dict(
            title="The Statutory Maternity Pay (Compensation of Employers) and Miscellaneous Amendment Regulations 1994 (SI 1994/1882) regs 3 and 4",
            href="https://www.legislation.gov.uk/uksi/1994/1882/regulation/4",
        ),
    ]

    def formula(firm, period, parameters):
        family_pay = firm("firm_statutory_family_pay", period)
        if not (family_pay != 0).any():
            # No firm has family pay, so nothing is recovered. Return before
            # the small employer test, which reads the previous year's
            # parameters, and those may not reach back (as in
            # firm_prior_year_secondary_class_1_liabilities).
            return np.zeros(firm.count)
        r = parameters(period).gov.hmrc.statutory_payments.recovery
        small = firm("firm_is_small_employer_for_statutory_pay", period)
        rate = where(
            small,
            1 + r.small_employer.compensation_rate,
            r.standard_rate,
        )
        return rate * family_pay
