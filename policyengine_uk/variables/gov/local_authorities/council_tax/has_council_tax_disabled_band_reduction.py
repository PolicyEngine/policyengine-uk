from policyengine_uk.model_api import *


class has_council_tax_disabled_band_reduction(Variable):
    value_type = bool
    entity = Household
    label = "Gets the council tax disabled band reduction"
    documentation = (
        "Whether the council charges this home less because it is adapted "
        "for a disabled resident: the band below, or five ninths of Band D "
        "for a band A home. The home must be the "
        "main residence of someone substantially and permanently disabled, "
        "and have a room mainly used for their needs, a second bathroom or "
        "kitchen, or space for a wheelchair used indoors. Someone liable must "
        "also have applied. A disability benefit alone doesn't show any of "
        "this, so it stays false until a user or dataset sets it. It "
        "describes the whole model year."
    )
    definition_period = YEAR
    default_value = False
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.legislation.gov.uk/uksi/1992/554/regulation/3",
        "https://www.legislation.gov.uk/uksi/1992/1335/made",
    )
