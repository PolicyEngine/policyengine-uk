from policyengine_uk.model_api import *


class foster_child_work_agreed_for_free_hours(Variable):
    value_type = bool
    entity = Person
    label = "Outside work agreed in this foster child's care plan"
    documentation = (
        "Set on each looked-after child whose placing authority agrees "
        "that all required outside work fits this child's care plan. "
        "Defaults to no. Identify the adults separately with is_foster_parent "
        "and report ended or unpaid work on each adult using "
        "foster_parent_work_agreed_for_free_hours."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2016/1257/regulation/4A/2018-09-01",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/8",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/14",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/15",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/16",
    )


class foster_parent_work_agreed_for_free_hours(Variable):
    value_type = bool
    entity = Person
    label = "Outside work still qualifies for foster family free hours"
    documentation = (
        "For each adult, including a partner who does not foster, enter no "
        "if reported work is only fostering or voluntary work, or the paid "
        "job ended before the declaration. If new work followed, answer for the "
        "work that goes on: a partner who does not foster answers yes if that "
        "work alone meets the minimum income, and otherwise no, unless a "
        "start-up period or leave applies. Enter earnings only in the year "
        "earned. From 2023–24, if you only foster, enter no. Enter as "
        "self-employment income only the taxable profit left after "
        "qualifying care relief, which is usually nil: the model doesn't work "
        "out that relief and would tax the full pay. From 2023–24, a foster parent "
        "with a looked-after child in the family needs no minimum profit for "
        "their own children, even without care-plan agreement or outside work. "
        "The £100,000 limit and partner conditions still apply. Employment "
        "income with a no answer represents a job that ended. "
        "By default reported pay or profit is assumed to be continuing paid "
        "work outside fostering, consistent with the child's agreement. "
        "Hours without pay, profit or a trading loss do not count. "
        "Yes alone does not establish work. This answer covers the whole "
        "funding year. If it changes, run each affected term with the answer "
        "at its declaration and count only that term's hours."
    )
    definition_period = YEAR
    default_value = True
    reference = (
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/16",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/17",
    )
