from policyengine_uk.model_api import *


class additional_residential_property_purchased(Variable):
    label = "Residential property bought (additional)"
    documentation = (
        "The price paid for a single residential property bought in the year "
        "that is not a replacement of the household's main residence, such as "
        "a second home or a property to let, so that the higher rates for "
        "additional dwellings apply (Finance Act 2003 Schedule 4ZA). Only "
        "include the value of a single purchase. A main-residence purchase "
        "(property_purchased) does not imply one: the household's stock of "
        "other residential property (other_residential_property_value) is not "
        "a purchase, so this is nil unless set directly or by a dataset that "
        "imputes additional-dwelling purchases. "
        "In a simulation of a household situation, it applies only to the "
        "year it is entered for, so one purchase is taxed once. Enter a "
        "purchase in another year for that year. Otherwise no later purchase "
        "is assumed. Enter the model year. A month or day keeps the previous "
        "annual result (often no tax) and adds nothing in later years. "
        "A 1 January start selects the named year. In a dataset "
        "it carries into later years, where the buyers stand for each later "
        "year's buyers."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = dict(
        title="Finance Act 2003 Schedule 4ZA",
        href="https://www.legislation.gov.uk/ukpga/2003/14/schedule/4ZA",
    )

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable=baseline_variable)
        # Preserve pence when the purchase is taxed at the main residential rates.
        self.dtype = np.float64
