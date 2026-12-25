from policyengine_uk.model_api import *


class has_other_lone_pensioner_allowance_disregard(Variable):
    value_type = bool
    entity = Person
    label = "Disregarded for Lone Pensioner Allowance in another category"
    documentation = (
        "Whether Lone Pensioner Allowance ignores this resident for a reason "
        "the model can't work out (paragraphs 1 to 5 of the Schedule): they "
        "are a live-in carer giving the pensioner at least 35 hours of care a "
        "week, or are cared for in that way by the pensioner, where the "
        "person cared for is entitled to a listed disability benefit and the "
        "two aren't a couple; they live in a hospital, or live and are cared "
        "for in a nursing or residential care home; or a doctor certifies "
        "that they are severely mentally impaired. It stays false until a "
        "user or dataset sets it."
    )
    definition_period = YEAR
    default_value = False
    set_input = set_input_dispatch_by_period
    reference = "https://www.legislation.gov.uk/nisr/2008/124/schedule"
