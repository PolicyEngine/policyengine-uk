from policyengine_uk.model_api import *
from policyengine_uk.utils.entries_for_one_year import (
    calculate_without_carrying_over,
)


class claims_married_couples_allowance(Variable):
    value_type = bool
    entity = BenUnit
    label = "Claims Married Couple's Allowance"
    documentation = (
        "Whether the couple claims Married Couple's Allowance. It is false "
        "unless it is entered, because the survey does not record claims. One "
        "spouse or civil partner must have been born before 6 April 1935, which "
        "the model checks. In a household entered by hand with ages alone, "
        "that takes a person of 92 or more in 2026-27; for a person of 91, "
        "enter date_of_birth. They must live together, and the one who gets it "
        "must meet the residence conditions of s. 56, which it does not check. "
        "A couple that claims it cannot also use Marriage Allowance (s. "
        "55B(2)(d)), even if the claim gives nothing: the model makes no "
        "election for it, and refuses one entered beside the claim. For a marriage "
        "on or after 5 December 2005, or a civil partnership, also set "
        "married_couples_allowance_goes_to_husband to false. A civil "
        "partnership that a marriage from before that date was converted into "
        "keeps the older rules, so leave it true there, unless the couple has "
        "elected for the newer rules (s. 45(2A)(b)). If one spouse is 20 or "
        "more years younger than the other, also set is_claimant_or_partner to "
        "true for both, or the model takes the younger for a son or daughter. "
        "An entry counts only for its own tax year, whoever else is in the "
        "simulation: enter it again for each later year. An amount other "
        "than nil in married_couples_allowance for either of the couple is "
        "used instead of the claim. An entered nil is not, so to have no "
        "allowance leave the claim out."
    )
    definition_period = YEAR
    default_value = False
    calculate_output = calculate_without_carrying_over
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/3/section/45",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/46",
    )
