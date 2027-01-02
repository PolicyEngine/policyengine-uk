from policyengine_uk.model_api import *


class is_full_year_category_a_director(Variable):
    label = (
        "Full-year director, one employment (own rates in 2015–16, 2022–23 and 2023–24)"
    )
    documentation = (
        "Declares directorship throughout the tax year, one employment and "
        "category A until State Pension age, or from the 21st birthday in 2022–23 "
        "(the 25th for an apprentice). Model year 2022 uses this fact for "
        "employee "
        "and employer National Insurance, and model year 2023 for employee "
        "National Insurance. Both years' employee rates also set the National "
        "Insurance that income-related ESA takes off the director's pay. In "
        "2015–16 a director in a contracted-out scheme can also use this "
        "input despite being outside category A. Annual rebate limits apply. "
        "When the rebate absorbs calculated primary NI, the Class 4 maximum "
        "uses the £8,060 annual threshold for a single job. In "
        "other years National Insurance is the ordinary one, but the earnings "
        "tests of ESA and Carer's Allowance take off the director's "
        "contribution worked out on the year. A value entered for one year carries forward to later years, "
        "like other inputs. It does not describe appointment years, payroll "
        "timing or a whole year in category M (under 21) or H (apprentice "
        "under 25). For employer NI in 2022–23, set it for a full-year "
        "director moving from M or H to A on their birthday. Earlier "
        "month-end payments use the annual bands first. Cold Weather Payment "
        "treats the director as holding office in every year this is true, even "
        "without pay."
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
