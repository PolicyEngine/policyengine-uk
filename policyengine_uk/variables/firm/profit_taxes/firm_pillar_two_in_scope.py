from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_pillar_two_in_scope(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is in scope of the Pillar Two top-up taxes"
    documentation = (
        "Whether the firm is in scope of the domestic top-up tax and the "
        "multinational top-up tax: located in the UK and not an excluded "
        "entity, where it, or the group it belongs to, had revenue above 750 "
        "million euros (scaled to the length of the period) in at least 2 of "
        "the 4 previous accounting periods (Finance (No. 2) Act 2023 s.266 "
        "for the domestic tax; s.129 sets the same revenue test for a "
        "multinational group). The domestic test also covers groups with "
        "members only in the UK and single entities, which pay no "
        "multinational top-up tax: they have no "
        "firm_pillar_two_multinational_excess_profit. The domestic tax "
        "excludes more entities: those excluded from the multinational tax "
        "and also, among others, other UK REITs and some asset holding "
        "companies, securitisation companies and investment entities (s.267). "
        "For a firm in scope of one tax only, set this to true and leave the "
        "other tax's inputs unset. The firm data cannot test the group's "
        "revenue history, so this is supplied. Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/section/266",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/129",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/267",
    )
