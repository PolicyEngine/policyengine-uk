from policyengine_uk.model_api import *


class claims_blind_persons_allowance(Variable):
    value_type = bool
    entity = Person
    label = "Claims Blind Person's Allowance"
    documentation = (
        "Whether the person makes a claim for Blind Person's Allowance that "
        "meets the conditions of ITA 2007 s. 38. It is false unless it is "
        "entered, because the survey does not record claims. The model checks "
        "only is_blind, which records a consultant's certificate, so enter "
        "true only if the rest holds too. In England and Wales the person must "
        "be registered with the council as severely sight impaired for some of "
        "the year, or register the next year on a certificate dated this year. "
        "In Scotland and Northern Ireland, where there is no such register, "
        "they must be unable to do any work for which eyesight is essential. "
        "They must also meet the residence conditions of s. 56."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/3/section/38",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/56",
    )
