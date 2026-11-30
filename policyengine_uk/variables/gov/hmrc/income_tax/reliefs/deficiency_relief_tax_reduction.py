from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax_reductions import (
    deficiency_rate_bands,
    deficiency_reduction,
    earlier_tax_reductions,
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
        year = period.start.year
        property_income = person("taxable_property_income_after_allowances", period)
        property_start = max_(
            0, person("non_savings_income_after_allowances", period) - property_income
        )
        savings = max_(
            0,
            person("taxable_savings_interest_income", period)
            - person("received_allowances_savings_income", period),
        )
        dividends = max_(
            0,
            person("taxable_dividend_income", period)
            - person("received_allowances_dividend_income", period),
        )
        bands = deficiency_rate_bands(
            income_tax,
            year,
            person("pays_scottish_income_tax", period) & (year >= 2017),
            person("gift_aid_grossed_up", period),
            person("earned_taxable_income", period),
            property_start,
            property_income,
            person("higher_rate_savings_income", period),
            person("non_savings_taxable_income", period) + savings,
            dividends,
        )
        reduction = deficiency_reduction(remaining, bands)
        earlier = earlier_tax_reductions(income_tax, "deficiency_relief_tax_reduction")
        tax_left = max_(
            0, person("income_tax_pre_charges", period) - add(person, period, earlier)
        )
        return min_(reduction, tax_left)
