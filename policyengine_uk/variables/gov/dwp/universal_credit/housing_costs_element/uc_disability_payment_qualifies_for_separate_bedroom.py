from policyengine_uk.model_api import *


class uc_disability_payment_qualifies_for_separate_bedroom(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Receives a qualifying disability payment for a separate Universal Credit bedroom"
    defined_for = "cannot_reasonably_share_bedroom_due_to_disability"
    documentation = (
        "The model reads the DLA care category, Attendance Allowance, Armed "
        "Forces Independence Payment and PIP daily living. Supply this flag "
        "for a disability payment with no separate model input, including "
        "qualifying devolved equivalents."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/11",
    )

    def formula_2013(person, period, parameters):
        p = parameters(period).gov.dwp
        dla = person("dla_sc_category", period)
        qualifying_dla = (dla == dla.possible_values.MIDDLE) | (
            dla == dla.possible_values.HIGHER
        )
        attendance = person("attendance_allowance", period)
        aa_category = person("aa_category", period)
        higher_attendance = (aa_category == aa_category.possible_values.HIGHER) | (
            attendance >= p.attendance_allowance.higher * WEEKS_IN_YEAR
        )
        qualifies_by_attendance = where(
            p.LHA.separate_bedrooms.any_attendance_rate,
            (attendance > 0)
            | (person("armed_forces_independence_payment", period) > 0),
            higher_attendance,
        )
        qualifying_adult_payment = qualifies_by_attendance | (
            person("pip_dl", period) > 0
        )
        return qualifying_dla | (
            (person("age", period) >= 16) & qualifying_adult_payment
        )
