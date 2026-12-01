from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax_reductions import (
    deficiency_reductions,
    earlier_tax_reductions,
    person_deficiency_bands,
)


class deficiency_relief_tax_reduction(Variable):
    label = "Tax reduction for a life policy or contract deficiency"
    documentation = (
        "Applies the supplied qualifying deficiency to income charged at "
        "the relevant rates, in the order that gives the largest reduction "
        "from 2024-25. Earlier years give priority to upper-rate dividends. "
        "The reduction is limited to the Step 5 tax left after the preceding "
        "Step 6 reductions."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        dict(
            title="Income Tax (Trading and Other Income) Act 2005 s. 539",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/539",
        ),
        dict(
            title="Income Tax Act 2007 s. 29",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/29",
        ),
    ]

    def formula(person, period, parameters):
        remaining = max_(0, person("deficiency_relief", period))
        if not np.any(remaining):
            return remaining

        income_tax = parameters(period).gov.hmrc.income_tax
        bands = person_deficiency_bands(person, period, income_tax)
        reduction = sum(deficiency_reductions(remaining, bands).values())
        earlier = earlier_tax_reductions(income_tax, "deficiency_relief_tax_reduction")
        tax_left = max_(
            0, person("income_tax_pre_charges", period) - add(person, period, earlier)
        )
        return min_(reduction, tax_left)
