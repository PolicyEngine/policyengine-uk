from policyengine_uk.model_api import *


class uc_disability_payment_qualifies_for_separate_bedroom(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Receives a qualifying disability payment for a separate Universal Credit bedroom"
    defined_for = "cannot_reasonably_share_bedroom_due_to_disability"
    documentation = (
        "The model checks middle or higher DLA care or Child Disability "
        "Payment care. For adults it also checks PIP or Adult Disability "
        "Payment daily living and qualifying attendance payments. The "
        "annual snapshot first applies the 27 January 2025 attendance rule "
        "in model year 2025. From that year the model counts either ordinary "
        "Attendance Allowance rate and Armed Forces Independence Payment. "
        "Earlier model years use higher-rate ordinary Attendance Allowance "
        "for this part of the test. Supply this flag for a qualifying "
        "payment without a separate model input."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/11",
    )

    def formula_2013(person, period, parameters):
        qualifies = person("dla_sc_middle_plus", period)
        # The child rule precedes the model's Attendance Allowance and PIP
        # rates (April 2015). The joint-renter rule starts in April 2017.
        if period.start.year < 2015:
            return qualifies

        variables = person.simulation.tax_benefit_system.variables
        if "has_middle_or_higher_cdp_care_award" in variables:
            qualifies = qualifies | person(
                "has_middle_or_higher_cdp_care_award", period
            )

        adult = (person("age", period) >= 16) & person(
            "cannot_reasonably_share_bedroom_due_to_disability", period
        )
        if not adult.any():
            return qualifies

        p = parameters(period).gov.dwp
        if p.LHA.separate_bedrooms.any_attendance_rate:
            attendance = person("uc_receives_attendance_allowance", period)
        else:
            category = person("aa_category", period)
            attendance = (category == category.possible_values.HIGHER) | (
                person("attendance_allowance", period)
                >= p.attendance_allowance.higher * WEEKS_IN_YEAR
            )
        qualifies_as_adult = attendance | (person("pip_dl", period) > 0)
        if "adp_daily_living" in variables:
            qualifies_as_adult = qualifies_as_adult | (
                person("adp_daily_living", period) > 0
            )
        return qualifies | (adult & qualifies_as_adult)
