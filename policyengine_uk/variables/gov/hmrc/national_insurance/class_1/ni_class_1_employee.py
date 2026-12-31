from policyengine_uk.model_api import *
from policyengine_uk.utils.employee_ni import has_primary_payment
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class ni_class_1_employee(Variable):
    label = "NI Class 1 employee-side contributions"
    documentation = (
        "Enter ni_class_1_employee_primary as the main contribution actually "
        "paid after any contracted-out rebate, excluding additional NI. "
        "The calculated primary component is before the rebate. An entered "
        "payment is used as supplied for Class 4. For two jobs, enter combined "
        "qualifying earnings in ni_class_1_contracted_out_earnings."
    )
    entity = Person
    definition_period = MONTH
    value_type = float
    unit = GBP
    defined_for = "ni_class_1_primary_liable"
    reference = [
        "https://www.legislation.gov.uk/ukpga/1992/4/section/8",
        "https://www.legislation.gov.uk/ukpga/1993/48/section/41/2015-04-06",
    ]

    def formula(person, period, parameters):
        # Regulation 100(4) needs the unreduced primary amount for Class 4.
        primary = person("ni_class_1_employee_primary", period)
        additional = person("ni_class_1_employee_additional", period)
        rebate = parameters(period).gov.hmrc.national_insurance.class_1.contracted_out
        # An entered main contribution is already paid, including any
        # reduced-rate election under section 41(3).
        if not rebate.employee_rate or is_supplied_input(
            person, "ni_class_1_employee_primary", period, primary
        ):
            return primary + additional
        band = person("ni_class_1_contracted_out_earnings", period)
        base = primary
        if np.any(primary < 0) and not has_primary_payment(person, period.this_year):
            base = max_(primary, 0)
        return primary - min_(base, band * rebate.employee_rate) + additional
