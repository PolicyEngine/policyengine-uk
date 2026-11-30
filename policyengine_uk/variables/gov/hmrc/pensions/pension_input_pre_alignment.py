from policyengine_uk.model_api import *


class pension_input_pre_alignment(Variable):
    value_type = float
    entity = Person
    label = "Pension input amount for the pre-alignment part of 2015–16"
    documentation = (
        "Supply the statutory part of the annual pension input amount "
        "attributed to 6 April to 8 July 2015 for a person who was a member "
        "of a registered pension scheme at any time in that period. Enter "
        "zero for such a member with no input then. If left unset, the "
        "standard charge uses the £40,000 annual limit, as for a person "
        "who first joined after alignment."
    )
    default_value = -1
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/228C/2015-11-18"
