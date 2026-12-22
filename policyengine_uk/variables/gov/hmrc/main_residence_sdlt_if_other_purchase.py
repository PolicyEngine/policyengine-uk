from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.hmrc.sdlt_on_residential_property_transactions import (
    main_residence_sdlt,
)


class main_residence_sdlt_if_other_purchase(Variable):
    label = "SDLT on the main residence as a repeat buyer"
    documentation = (
        "Stamp Duty Land Tax at standard rates if the household bought its "
        "main residence this year as a repeat buyer. This assumes a purchase "
        "even when expected_sdlt records none. No tax total includes this charge."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    defined_for = "sdlt_liable"
    reference = "https://www.legislation.gov.uk/ukpga/2003/14/section/55"

    def formula(household, period, parameters):
        return main_residence_sdlt(
            household("main_residence_value", period),
            first_home=False,
            main=parameters(period).gov.hmrc.stamp_duty.residential.purchase.main,
        )
