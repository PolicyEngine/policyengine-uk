from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import (
    QUARTERS_IN_YEAR,
    quarters_without_award,
)


class tax_free_childcare_eligible_declaration_periods(Variable):
    value_type = int
    entity = BenUnit
    label = "Tax-Free Childcare eligible declaration periods"
    documentation = (
        "The number of three-month declaration periods in the year, up to "
        "four, for which the family holds an eligible Tax-Free Childcare "
        "account. Enter nothing for a whole year: an eligible family then has "
        "four, except in 2021-22 where Universal Credit is payable for some "
        "months: it isn't eligible in a quarter with an assessment period with "
        "an award. Enter 0 for a family with no account. A number from one to "
        "three has no dates, so the model can't tell whether a period falls "
        "while the scheme is open to a child or while a disability benefit is "
        "paid. It keeps a cautious reading for that family. The child gets "
        "that share of the child's own share of the year "
        "(tax_free_childcare_child_share_of_year). A disability benefit does "
        "not make a child disabled, but is_disabled_for_benefits and is_blind "
        "do. A whole year's top-up is weighed against Universal Credit. Any "
        "top-up ends the Childcare Grant for the year. If one family in a "
        "simulation has an entry, give every family one: a family left out "
        "counts as 0."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/28/section/5",
        "https://www.legislation.gov.uk/ukpga/2014/28/section/11",
        "https://www.legislation.gov.uk/uksi/2015/448/regulation/5",
        "https://www.legislation.gov.uk/uksi/2015/448/regulation/9",
        "https://www.legislation.gov.uk/uksi/2015/522/regulation/4",
        "https://www.legislation.gov.uk/uksi/2015/522/regulation/12",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.hmrc.tax_free_childcare
        eligible = benunit("tax_free_childcare_eligible", period)
        quarters = quarters_without_award(benunit, period, parameters)
        if quarters is None:
            return eligible * p.declaration_periods_per_year
        return eligible * quarters * p.declaration_periods_per_year // QUARTERS_IN_YEAR
