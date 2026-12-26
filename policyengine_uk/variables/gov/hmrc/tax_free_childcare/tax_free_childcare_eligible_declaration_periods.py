from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.hmrc.tax_free_childcare._top_up import (
    tax_free_childcare_declaration_periods,
)


class tax_free_childcare_eligible_declaration_periods(Variable):
    value_type = int
    entity = BenUnit
    label = "Tax-Free Childcare eligible declaration periods"
    documentation = (
        "The number of three-month declaration periods in the year, up to "
        "four, for which the family holds an eligible Tax-Free Childcare "
        "account: four for an eligible family unless entered. The number does "
        "not say which periods they are, so the model takes them to fall, as "
        "far as they can, while the scheme is open to each child. A child gets "
        "the smaller of these quarters of the year and the child's own share "
        "of it (tax_free_childcare_child_share_of_year). For a family whose "
        "periods fall partly after a child's last September, or before the "
        "scheme opened to the child, that is more than the law gives that "
        "child: enter only the periods in which the child qualifies."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2015/448/regulation/9"

    def formula(benunit, period, parameters):
        eligible = benunit("tax_free_childcare_eligible", period)
        return eligible * tax_free_childcare_declaration_periods(
            benunit, period, parameters
        )
