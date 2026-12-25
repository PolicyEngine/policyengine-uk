from policyengine_uk.model_api import *


class share_of_domestic_rates(Variable):
    value_type = float
    entity = BenUnit
    label = "Family's share of household domestic rates"
    definition_period = YEAR
    unit = "/1"
    # When another family supplies a share, core fills omitted rows with
    # this value instead of evaluating the formula for those rows.
    default_value = -1.0
    reference = "https://www.legislation.gov.uk/nisr/2017/184/regulation/11"
    documentation = (
        "Enter each liable family's fraction of the rates bill. Shares for "
        "the home should sum to one. Without a supplied share the model uses "
        "rent liability as an approximation, including for joint owners."
    )

    def formula(benunit, period, parameters):
        return benunit("share_of_household_rent", period)
