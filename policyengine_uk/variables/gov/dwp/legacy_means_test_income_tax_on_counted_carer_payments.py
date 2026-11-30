from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    variable_with_person_inputs_replaced,
)


def legacy_means_test_carer_inputs(person, period):
    """Return replacement inputs when the means tests disregard carer income."""
    paid = person("carer_support_payment", period)
    counted = person("legacy_means_test_carer_support_payment", period)
    supplement = person("scottish_carer_supplement", period)
    if not ((paid != counted) | (supplement != 0)).any():
        return {}
    return {
        "carer_support_payment": counted,
        "scottish_carer_supplement": np.zeros_like(supplement),
    }


def calculate_with_counted_carer_payments(population, period, output):
    """Apply the carer disregards consistently to a tax or earnings calculation."""
    person = population if population.entity.is_person else population.members
    inputs = legacy_means_test_carer_inputs(person, period)
    if inputs:
        return variable_with_person_inputs_replaced(
            person.simulation, period, inputs, output
        )
    return population(output, period)


class legacy_means_test_income_tax_on_counted_carer_payments(Variable):
    value_type = float
    entity = Person
    label = "Legacy means-test income tax after Scottish carer disregards"
    documentation = (
        "Pension Credit, Housing Benefit and Income Support deduct income tax "
        "on counted income. The model calculates the deduction with Carer "
        "Support Payment capped at the equivalent payable Carer's Allowance "
        "and with the Scottish Carer Supplement removed."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/33",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2026/246/made",
    )

    def formula(person, period, parameters):
        return calculate_with_counted_carer_payments(
            person, period, "legacy_means_test_deducted_income_tax"
        )
