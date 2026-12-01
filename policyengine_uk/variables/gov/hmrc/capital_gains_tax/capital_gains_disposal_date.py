from policyengine_uk.model_api import *


class capital_gains_disposal_date(Variable):
    label = "Effective disposal date for capital gains tax"
    documentation = (
        "Effective disposal date when the person's gains for the tax year come "
        "from disposals on one date. Use the date that applies under the "
        "transitional rules, including any statutory deeming. The calculation "
        "uses this date for the main rates and relief limits. An omitted date "
        "or a date outside the tax year uses the annual parameter values."
    )
    entity = Person
    definition_period = YEAR
    value_type = date
    unit = "date"
    default_value = date(9999, 1, 1)
    reference = "https://www.legislation.gov.uk/ukpga/2025/8/schedule/2/enacted"
