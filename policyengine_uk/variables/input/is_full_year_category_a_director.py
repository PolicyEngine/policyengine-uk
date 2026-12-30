from policyengine_uk.model_api import *


class is_full_year_category_a_director(Variable):
    label = "Full-year director, one employment (2015–16, 2022–23 and 2023–24)"
    documentation = (
        "Declares directorship throughout the tax year, one employment and "
        "category A until State Pension age. Model year 2022 uses this fact for "
        "employee "
        "and employer National Insurance, and model year 2023 for employee "
        "National Insurance. Both years' employee rates also set the National "
        "Insurance that income-related ESA takes off the director's pay. In "
        "2015–16 a director in a contracted-out scheme can also use this "
        "input despite being outside category A. Annual rebate limits apply. "
        "When the rebate absorbs calculated primary NI, the Class 4 maximum "
        "uses the £8,060 annual threshold for a single job. In "
        "other years the rates did not change during "
        "the year, so directors pay the ordinary rates and the fact changes no "
        "National Insurance. A value entered for one year carries forward to later years, "
        "like other inputs. It does not describe appointment years, payroll "
        "timing or other categories, such as those of a director under 21 and "
        "an apprentice director under 25."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    default_value = False
    reference = [
        "https://www.gov.uk/employee-directors",
        "https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2022-to-2023",
        "https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2023-to-2024",
    ]
