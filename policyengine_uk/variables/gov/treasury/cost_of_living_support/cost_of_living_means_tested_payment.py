from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input_arrays


def _february_entitlement(benunit, period, p):
    """Use 2022-23 awards with the 2023 Act qualifying conditions."""
    previous = period.last_year
    simulation = benunit.simulation
    inputs = supplied_input_arrays(simulation)
    if any(year == previous for _, year, _ in inputs):
        return _qualifies(benunit, previous, p)

    # A single-year case has no history. Hold its inputs (including any
    # directly supplied awards) constant, but calculate unsupplied awards
    # under the rules for 2022-23. Keep that assumption local.
    name = "february_2023_entitlement"
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        for variable, year, value in inputs:
            if year == period:
                branch.set_input(variable, previous, value)
        return _qualifies(branch.populations[benunit.entity.key], previous, p)
    finally:
        simulation.branches.pop(name, None)


class cost_of_living_means_tested_payment(Variable):
    label = "Means-tested cost-of-living payment"
    documentation = (
        "The means-tested Cost of Living Payments to the benefit unit in the "
        "year. Under the Social Security (Additional Payments) Acts 2022 and "
        "2023 a person means an individual or a couple, so each benefit unit "
        "qualifies on its own. The Secretary of State pays a benefit unit "
        "with a qualifying benefit, and HMRC pays one with a qualifying tax "
        "credit and no qualifying benefit. In 2022-23 HMRC pays a benefit "
        "unit on tax credits alone only where its yearly award of either "
        "credit reaches minimum_tax_credit_award. In 2023-24 the first "
        "payment uses 2022-23 entitlement and the other two use 2023-24."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/2022/38/section/1",
        "https://www.legislation.gov.uk/ukpga/2022/38/section/2",
        "https://www.legislation.gov.uk/ukpga/2022/38/section/4",
        "https://www.legislation.gov.uk/ukpga/2023/7/section/1",
        "https://www.legislation.gov.uk/ukpga/2023/7/section/3",
        "https://www.legislation.gov.uk/uksi/2023/361/made",
        "https://www.legislation.gov.uk/uksi/2023/1017/made",
        "https://www.legislation.gov.uk/uksi/2023/1352/made",
    ]

    def formula(benunit, period, parameters):
        p = parameters(
            period
        ).gov.treasury.cost_of_living_support.means_tested_households
        current = _qualifies(benunit, period, p)
        if not p.first_payment:
            return p.amount * current

        # The second and third qualifying periods both fall in 2023-24.
        first = _february_entitlement(benunit, period, p)
        return p.first_payment * first + (p.amount - p.first_payment) * current


def _qualifies(benunit, period, p):
    on_benefit = add(benunit, period, p.qualifying_benefits) > 0
    # The formula tests each credit's own award against the minimum,
    # following "the credit in question" in section 2(2) of the 2022 Act,
    # not the credits' sum.
    on_tax_credit = False
    for credit in p.qualifying_tax_credits:
        award = benunit(credit, period)
        on_tax_credit = on_tax_credit | (
            (award > 0) & (award >= p.minimum_tax_credit_award)
        )
    return on_benefit | on_tax_credit
