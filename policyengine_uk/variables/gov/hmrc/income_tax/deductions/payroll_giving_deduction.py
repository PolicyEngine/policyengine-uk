from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import exact_total
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.unrelated_inputs import entered_in_period


class payroll_giving_deduction(Variable):
    value_type = float
    entity = Person
    label = "Payroll Giving withheld from this year's pay"
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/section/713"

    def formula(person, period, parameters):
        donation = person("payroll_giving", period)
        # A current entry already states the amount actually withheld.
        if entered_in_period(person, "payroll_giving", period):
            return donation
        if not donation.any():
            return donation

        # Only cash pay can fund a carried gift. Employment benefits here
        # are statutory pay, separate from taxable benefits in kind.
        # Before 2015 the labour supply parameters are unavailable. Use
        # the wages the simulation stores before behavioural responses.
        wages = (
            "employment_income_before_lsr"
            if period.start.year < 2015
            else "employment_income"
        )
        pay = exact_amount(person(wages, period)) + exact_total(
            person, period, "employment_benefits"
        )
        return min_(donation, max_(0, pay))
