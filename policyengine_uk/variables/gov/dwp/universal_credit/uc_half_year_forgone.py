from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import _supplied_value
from policyengine_uk.variables.gov.dwp.universal_credit.forgoes_universal_credit_for_tax_free_childcare import (
    what_each_claim_is_worth,
)


class uc_half_year_forgone(Variable):
    value_type = int
    entity = BenUnit
    label = "Half of the year without Universal Credit, for Tax-Free Childcare"
    documentation = (
        "The half of 2021-22 in which a family takes Tax-Free Childcare and "
        "claims Universal Credit only for the other: 1 for the six assessment "
        "periods with the uplift (6 April to 5 October), 2 for the six after "
        "it, 0 for neither. A family does so where a claim for one half, with "
        "its Scottish Child Payment and less the top-up it costs, is worth more "
        "than a claim for the whole year and no less than none "
        "(forgoes_universal_credit_for_tax_free_childcare). Each half is two "
        "quarters, the entitlement periods of Tax-Free Childcare. Other years "
        "have one award for the year, and 0, and so does a family whose choice "
        "for the year is an input."
    )
    definition_period = YEAR
    defined_for = "claims_universal_credit"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/5/section/1",
        "https://www.legislation.gov.uk/ukpga/2014/28/section/11",
    )

    def formula(benunit, period, parameters):
        entered = "forgoes_universal_credit_for_tax_free_childcare"
        if _supplied_value(benunit, entered, period) is not None:
            return np.zeros(benunit.count, dtype=int)
        found = what_each_claim_is_worth(benunit, period, parameters)
        if found is None or len(found[1]) == 1:
            return np.zeros(benunit.count, dtype=int)
        can_choose, claims = found
        whole, first, second = [brings - top_up for brings, top_up in claims]
        best = max_(first, second)
        # Half a penny more is no more: the sums are not exact.
        chooses = can_choose & (best > whole + 0.005) & (best >= 0)
        # One test for the year leaves no half to choose.
        chooses &= ~benunit("uc_counts_the_whole_year", period)
        return where(chooses, where(first >= second, 2, 1), 0)
