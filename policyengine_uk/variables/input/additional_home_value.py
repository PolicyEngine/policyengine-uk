from policyengine_uk.model_api import *


class additional_home_value(Variable):
    label = "Additional home value"
    documentation = (
        "Current market value of one home the household owns besides its main "
        "residence, such as a second home or a home it lets. Enter the whole "
        "home's value, even where the household owns only a share: the High "
        "Value Council Tax Surcharge puts the home in a band by its whole "
        "value, and each joint owner is liable for the whole charge. Where "
        "joint owners live in different households, enter the home for one of "
        "them only. Leave out a home that a company or a trust owns, and one "
        "that is exempt from the surcharge or has a full discount. The 100% "
        "premium on a home left empty for 12 months or more is not added. Set "
        "additional_home_country too: without it there is no charge. Only the "
        "surcharge reads this value. Wealth, land and benefit capital read "
        "other_residential_property_value, which should include the "
        "household's share of this home. Values carried forward use the "
        "model's annual OBR house-price index."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = STOCK
    default_value = 0
    uprating = "gov.economic_assumptions.indices.obr.house_prices"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable=baseline_variable)
        # Match main_residence_value, so both homes meet the bands alike.
        self.dtype = np.float64
