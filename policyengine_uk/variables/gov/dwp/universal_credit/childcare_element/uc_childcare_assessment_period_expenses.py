from policyengine_uk.model_api import *


class uc_childcare_assessment_period_expenses(Variable):
    value_type = float
    default_value = -1
    entity = Person
    label = "Universal Credit childcare expenses attributable to an assessment period"
    definition_period = MONTH
    unit = GBP
    documentation = (
        "Enter net paid childcare charges on each child's row, keyed by "
        "the month the assessment period begins. Allocate payments to the "
        "assessment period under the reporting and attribution rules and "
        "leave out reimbursements and excluded charges. The model applies "
        "the September age cutoff on the care date. Where care spans the "
        "cutoff, enter only the portion for care before it and give the "
        "date of that care. These records replace annual childcare expenses "
        "for the benefit unit's April to March model year. Zero records "
        "no charges. An omitted month contributes no charges."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/33",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/34A",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/34",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/36",
    )

    def formula(person, period, parameters):
        return person.filled_array(-1, dtype=float)
