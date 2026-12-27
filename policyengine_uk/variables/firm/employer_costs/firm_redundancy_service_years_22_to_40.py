from policyengine_uk.model_api import *


class firm_redundancy_service_years_22_to_40(Variable):
    value_type = float
    entity = Firm
    label = "Redundancy service years from age 22 to 40"
    documentation = (
        "Years of continuous employment in which the employee was aged 22 to 40, "
        "summed over the employees the firm makes redundant in the year who are "
        "entitled to a redundancy payment (at least 2 years' continuous employment, "
        "ERA 1996 s.155; Employment Rights (Northern Ireland) Order 1996 Art. 190). "
        "Count back from the relevant date and stop at 20 years for each employee "
        "(s.162(3), Art. 197(3)); the model does not apply that cap. "
        "firm_statutory_redundancy_pay multiplies these years by "
        "gov.dbt.employment_rights.redundancy.weeks_per_year.from_22_to_40. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "year"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/162",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/155",
        "https://www.legislation.gov.uk/nisi/1996/1919/article/197",
    )
