from policyengine_uk.model_api import *
from policyengine_uk.utils.year_before import year_before


def _has_qualifying_award(benunit, period, p, among=None):
    """Whether the family has a qualifying award in ``period``: any at all, or
    one of those named in ``among``."""

    def considered(names):
        return [name for name in names if among is None or name in among]

    qualifies = benunit.filled_array(False)
    for benefit in considered(p.qualifying_benefits):
        qualifies = qualifies | (add(benunit, period, [benefit]) > 0)
    # The formula tests each credit's own award against the minimum,
    # following "the credit in question" in section 2(2) of the 2022 Act,
    # not the credits' sum.
    for credit in considered(p.qualifying_tax_credits):
        award = benunit(credit, period)
        qualifies = qualifies | ((award > 0) & (award >= p.minimum_tax_credit_award))
    return qualifies


def _had_qualifying_award(benunit, period, p, has_award):
    """Whether the family had a qualifying award in the year before, under this
    year's Act, as far as the entries for that year show.

    With no entry for that year, this year's award stands in for it. Where
    some of the family's income or capital is entered for this year alone,
    last year's award is worked out without it. That can only make an award
    likelier. So it can show that a family with an award this year had none
    last year, but not that a family without one did.
    """
    with year_before(benunit, period) as last_year:
        if last_year is None:
            return has_award
        family, told, complete, entered = last_year
        previous = period.last_year
        had_award = _has_qualifying_award(family, previous, p)
        award_entered = _has_qualifying_award(family, previous, p, among=entered)
        had_award = where(complete, had_award, (had_award & has_award) | award_entered)
        return where(told, had_award, has_award)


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
        "credit reaches minimum_tax_credit_award. The first payment of 2023-24 "
        "goes to an award in the month to 25 February 2023, so the model pays "
        "it on the award for 2022-23, and the other two on the award for "
        "2023-24. With nothing entered for 2022-23, all three follow the "
        "award for 2023-24."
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
        has_award = _has_qualifying_award(benunit, period, p)
        if p.first_payment == 0:
            return p.amount * has_award
        had_award = _had_qualifying_award(benunit, period, p, has_award)
        first_share = p.first_payment / (p.first_payment + p.later_payments)
        return p.amount * (first_share * had_award + (1 - first_share) * has_award)
