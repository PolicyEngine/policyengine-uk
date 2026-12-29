from policyengine_uk.model_api import *


class benunit_reported_capital(Variable):
    value_type = float
    entity = BenUnit
    label = "reported benefit unit capital"
    documentation = (
        "Savings and investments of the benefit unit's adults (the claimant "
        "and any partner) as recorded, such as the Family Resources Survey's "
        "benefit-unit financial total (finite nonnegative TOTCAPB4, otherwise "
        "finite nonnegative TOTCAPB3, otherwise -1). The data loader selects "
        "that total once, without summing claimant and partner totals again. "
        "This financial observation excludes property. Universal Credit uses "
        "it instead of financial savings, investments and covered Lifetime "
        "ISA proxies, while retaining countable property separately. Pension "
        "Credit also counts separately valued property alongside this report; "
        "setting pension_credit_reported_capital directly "
        "supplies a complete override. Housing Benefit uses this financial "
        "total for the family, adds its share of land and property, and shares "
        "the home's other savings among the families without a total. It does "
        "so only in the year the total was entered for: carried forward, the "
        "total counts for its own family alone, in a home without land or "
        "property. The projected years of a dataset count as entered, so "
        "change the total and the home's savings of a year together. Include "
        "countable ISAs and leave out capital the council disregards. "
        "Exclude land and property here. "
        "Use housing_benefit_reported_capital for a complete Housing Benefit "
        "total including countable land and property. "
        "Survey financial totals approximate countable financial capital: "
        "asset-specific disregards and valuations are not observed. Supply "
        "uc_reported_capital directly for a complete UC countable-capital "
        "override before the existing regulation 77 company substitution. "
        "A value set for one year is uprated into later years. Any "
        "negative value, including the default -1, means none is recorded, "
        "and each means test falls back to its household capital proxy. 0 "
        "records no financial capital."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    default_value = -1
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
