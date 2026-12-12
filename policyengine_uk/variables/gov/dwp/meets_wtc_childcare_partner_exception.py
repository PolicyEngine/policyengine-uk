from policyengine_uk.model_api import *


class meets_wtc_childcare_partner_exception(Variable):
    value_type = bool
    entity = Person
    label = "Meets a Working Tax Credit childcare partner exception"
    documentation = (
        "Whether a member of a couple meets the incapacity, hospital inpatient, "
        "prison or carer exception to the childcare work requirement. The "
        "formula uses disability and carer awards available in the model. "
        "Supply the condition directly for a qualifying case those inputs "
        "cannot identify, such as a hospital stay or custody."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2002/2005/regulation/13"

    def formula(person, period, parameters):
        meets_exception = person("is_disabled_for_benefits", period) | (
            add(
                person,
                period,
                [
                    "dla",
                    "pip",
                    "attendance_allowance",
                    "armed_forces_independence_payment",
                    "carers_allowance_pre_overlap",
                    "carer_support_payment_pre_overlap",
                ],
            )
            > 0
        )

        wtc = parameters(period).gov.dwp.tax_credits.working_tax_credit
        if wtc.scottish_disability_childcare_exception:
            meets_exception = (
                meets_exception
                | (person("child_disability_payment", period) > 0)
                | (person("adult_disability_payment", period) > 0)
            )
        return meets_exception
