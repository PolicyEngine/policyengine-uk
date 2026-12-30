from policyengine_uk.model_api import *
from policyengine_uk.utils.entries_for_one_year import (
    calculate_without_carrying_over,
)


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
        "They must also meet the residence conditions of s. 56. "
        "An entry counts only for its own tax year, whoever else is in the "
        "simulation: enter it again for each later year. An amount "
        "other than nil in blind_persons_allowance is used instead of the "
        "claim. An entered nil is not, so to have no allowance leave the claim "
        "out."
    )
    definition_period = YEAR
    default_value = False
    calculate_output = calculate_without_carrying_over
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/3/section/38",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/56",
    )
