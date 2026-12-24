from policyengine_uk.model_api import *


def private_school_vat_rate(gov, fees_exempt, year):
    """Mean VAT rate on a fiscal year's private school fees.

    `gov` holds the year's rates and `fees_exempt` the dated exemption.

    Finance Act 2025 s.47 takes education, vocational training and closely
    related board and lodging supplied by a private school out of the VAT
    Act 1994 Sch 9 Group 6 exemption (new Sch 9 Part 3), with effect for
    supplies on or after 1 January 2025 (s.49), so the fees bear the
    standard rate. The contributed reform rate can raise the rate on the
    fees but is never charged on top of the statutory rate: the fees bear
    VAT once, at the higher of the two.

    The exemption is read in each term, because s.49 looks at when the
    education is provided. The year's fees are taken to be equal for the
    summer, autumn and spring terms, so 2024-25 bears VAT on one term.
    """
    terms = (f"{year}-05-01", f"{year}-10-01", f"{year + 1}-02-01")
    reform_rate = gov.contrib.labour.private_school_vat
    rates = [
        max_(0 if fees_exempt(term) else gov.hmrc.vat.standard_rate, reform_rate)
        for term in terms
    ]
    return sum(rates) / len(rates)


def private_school_vat_liability(household, period, policy, fees_exempt, assumptions):
    """VAT on the household's fees.

    `policy` (a `gov` parameter node) and `fees_exempt` (the dated exemption)
    set the rate; `assumptions`
    (gov.simulation.private_school_vat) sets the mean fee and the share of
    fees that bears VAT net of the schools' input tax. The two are separate
    so that baseline_private_school_vat can apply baseline policy to this
    simulation's assumptions.

    Every imputed pupil is charged. The law excepts education in a nursery
    class (Sch 9 Part 3 item 1(b)) and charges 18-year-olds in sixth forms,
    but attends_private_school imputes pupils over all under-18s, calibrated
    to the total pupil count; policyengine-uk-data issue 568 moves the
    imputation to school ages.
    """
    pupils = add(household, period, ["attends_private_school"])
    return (
        pupils
        * assumptions.private_school_fees
        * assumptions.private_school_vat_basis
        * private_school_vat_rate(policy, fees_exempt, period.start.year)
    )


class private_school_vat(Variable):
    label = "private school VAT"
    documentation = (
        "VAT on the household's private school fees: pupils times the mean "
        "fee times the share of fees that bears VAT net of the schools' "
        "input tax, at the standard rate from 1 January 2025."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = "currency-GBP"
    reference = [
        "https://www.legislation.gov.uk/ukpga/2025/8/section/47/enacted",
        "https://www.legislation.gov.uk/ukpga/2025/8/section/49/enacted",
    ]

    def formula(household, period, parameters):
        gov = parameters(period).gov
        return private_school_vat_liability(
            household,
            period,
            gov,
            parameters.gov.hmrc.vat.private_school_fees_exempt,
            gov.simulation.private_school_vat,
        )
