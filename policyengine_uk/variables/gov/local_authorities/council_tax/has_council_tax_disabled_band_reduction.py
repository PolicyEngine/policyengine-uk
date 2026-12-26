from policyengine_uk.model_api import *


class has_council_tax_disabled_band_reduction(Variable):
    value_type = bool
    entity = Household
    label = "Qualifies for the council tax disabled band reduction"
    documentation = (
        "Whether the household's home qualifies for the council tax disabled "
        "band reduction in Great Britain. It is false until a user or dataset "
        "sets it, because the model can't work out the conditions, and a "
        "disability benefit doesn't prove them. All of these must hold "
        "(regulation 3 of SI 1992/554 in England and Wales and of SI "
        "1992/1335 in Scotland):\n"
        "- the home is the sole or main residence of someone who is "
        "substantially and permanently disabled, who may be a child and need "
        "not be the person liable;\n"
        "- it provides a room (other than a bathroom, kitchen or lavatory) "
        "used mainly by that person, a second bathroom or kitchen, or enough "
        "floor space for a wheelchair used indoors, and that person's "
        "disability makes it essential or of major importance to their "
        "well-being;\n"
        "- someone has applied to the council in writing for that financial "
        "year.\n\n"
        "The input describes the whole year and carries forward to later "
        "years until updated. Keep council_tax_band as the band in the "
        "valuation list."
    )
    definition_period = YEAR
    default_value = False
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.legislation.gov.uk/uksi/1992/554/regulation/3",
        "https://www.legislation.gov.uk/uksi/1992/1335/regulation/3",
    )
