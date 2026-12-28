from policyengine_uk.model_api import *


COMMENCEMENT_YEAR = 2024
# A day in the spring term of 2025, the first that bears VAT.
SPRING_TERM_2025 = "2025-02-01"
EXEMPTION = "gov.hmrc.vat.private_school_fees_exempt"


def private_school_vat_rate(gov, exempt_in_spring_2025, year):
    """Mean VAT rate on a fiscal year's private school fees.

    Finance Act 2025 s.47 takes education, vocational training and closely
    related board and lodging supplied by a private school out of the VAT
    Act 1994 Sch 9 Group 6 exemption (new Sch 9 Part 3), with effect for
    supplies on or after 1 January 2025 (s.49), so the fees bear the
    standard rate. The contributed reform rate can raise the rate on the
    fees but is never charged on top of the statutory rate: the fees bear
    VAT once, at the higher of the two.

    `gov` holds the year's rates and exemption. The year's exemption covers
    all its fees, except in 2024-25: s.49 looks at when the education is
    provided, so `exempt_in_spring_2025` settles that year's spring term. The
    summer, autumn and spring terms are taken to cost the same.
    """
    exempt = gov.hmrc.vat.private_school_fees_exempt
    spring_exempt = exempt_in_spring_2025 if year == COMMENCEMENT_YEAR else exempt
    reform_rate = gov.contrib.labour.private_school_vat

    def rate(term_exempt):
        return max_(0 if term_exempt else gov.hmrc.vat.standard_rate, reform_rate)

    return (2 * rate(exempt) + rate(spring_exempt)) / 3


def exempt_in_spring_2025(household, parameters):
    """Whether this simulation's policy exempts the spring term of 2025.

    The parameter holds one value for each year, taken on 30 April, so read the
    term from the dates the exemption was set for. A change made straight to
    2024's annual value, by a one-day reform key or a structural reform, covers
    the whole year.
    """
    from policyengine_uk.tax_benefit_system import projected_timelines

    annual = parameters.gov.hmrc.vat.private_school_fees_exempt("2024-01-01")
    system = household.simulation.tax_benefit_system
    timelines = getattr(system, "_projected_timelines", None) or projected_timelines()
    dated = timelines[EXEMPTION]

    def on(day):
        return next(entry.value for entry in dated if entry.instant_str <= day)

    return annual if annual != on("2024-04-30") else on(SPRING_TERM_2025)


def private_school_vat_liability(
    household, period, policy, exempt_in_spring_2025, assumptions
):
    """VAT on the household's fees.

    `policy` (a `gov` parameter node) and `exempt_in_spring_2025` set the rate;
    `assumptions` (gov.simulation.private_school_vat) sets the mean fee and the share of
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
        * private_school_vat_rate(policy, exempt_in_spring_2025, period.start.year)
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
            exempt_in_spring_2025(household, parameters),
            gov.simulation.private_school_vat,
        )
