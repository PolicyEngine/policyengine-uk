from policyengine_uk.model_api import *


class is_full_year_category_a_director(Variable):
    label = "Full-year category A director, one employment (employee NI, 2022–23 only)"
    documentation = (
        "The person was a director throughout the tax year with one employment "
        "and category A throughout. Cold Weather Payment treats the director "
        "as holding office in every year this is true, even without pay. "
        "The special employee NI rates apply only in 2022–23. This does not "
        "describe appointment years, other categories or payroll timing."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    default_value = False
    reference = [
        "https://www.gov.uk/employee-directors",
        "https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2022-to-2023",
    ]
