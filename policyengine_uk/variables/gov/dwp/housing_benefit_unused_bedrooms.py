from policyengine_uk.model_api import *


def has_spare_bedroom(benunit, period):
    # Only an explicit zero rules out a room. The default (-1) is unknown.
    return benunit.household("housing_benefit_unused_bedrooms", period) != 0


class housing_benefit_unused_bedrooms(Variable):
    value_type = int
    entity = Household
    definition_period = YEAR
    default_value = -1
    label = "Bedrooms unused by Housing Benefit occupiers"
    documentation = (
        "Number of bedrooms unused by the people who occupy the dwelling "
        "for Housing Benefit foster carers and adopters. Count a room "
        "used only by a child excluded "
        "from occupation under the placement rules. Zero means none. "
        "Each entry applies for the whole tax year supplied. If use changes "
        "during the year, model each arrangement separately for its share "
        "of the year. In any year without an entry (-1), the model assumes "
        "a spare bedroom."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/2",
    )

    def formula(household, period, parameters):
        return -1
