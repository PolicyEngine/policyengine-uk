"""The childcare charges that Universal Credit's childcare element covers."""

from policyengine_core.model_api import max_

from policyengine_uk.utils.capital_valuation import exact_amount
from policyengine_uk.utils.dates import add_months_to_yyyymmdd, birth_day

SIXTEENTH_BIRTHDAY = 16 * 12


def uc_childcare_charges(benunit, period, *, reconstruct_pennies=False):
    """The year's charges for children the claimants are responsible for.

    UC Regs 2013 reg. 33(1)(a) (NI: SR 2016/216 reg. 34(1)(b)) covers a child
    and a qualifying young person before the 1 September after their 16th
    birthday, "for whom the claimant is responsible". No one is responsible
    for a child whom a local authority looks after (reg. 4(6)(a)). A person
    counts for the whole tax year in which that 1 September falls. Costs
    entered for a claimant or partner are the family's own and count too.
    """
    person = benunit.members
    # Preserve UC arithmetic at exact exhaustion. Only the Scottish weekly
    # deduction reconstructs penny inputs before rounding.
    expenses = person("childcare_expenses", period)
    if reconstruct_pennies:
        expenses = exact_amount(expenses)
    charges = max_(expenses, 0)
    claimant = person("is_uc_assessed_claimant", period)
    sixteenth = add_months_to_yyyymmdd(birth_day(person, period), SIXTEENTH_BIRTHDAY)
    # Whoever turned 16 by 31 August last year reached that 1 September before
    # this tax year began.
    in_time = sixteenth >= (period.start.year - 1) * 10_000 + 901
    child = (
        person("is_child_or_qualifying_young_person_for_universal_credit", period)
        & ~person("is_uc_claimant", period)
        & in_time
    )
    return benunit.sum(charges * (claimant | child))
