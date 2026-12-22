from policyengine_uk.model_api import *


class firm_ssp_weeks(Variable):
    value_type = float
    entity = Firm
    label = "Firm employee-weeks of sickness for statutory sick pay"
    documentation = (
        "Employee-weeks of sickness on qualifying days, counted from the "
        "first qualifying day of every spell, for employees whose normal "
        "weekly earnings are at or above the lower earnings limit. Convert "
        "days to weeks by each employee's qualifying days in the week. Keep "
        "within the 28-week limit for each period of entitlement and link "
        "spells before supplying it: the model applies neither. Counted the "
        "same way under the rules before and after 6 April 2026; "
        "firm_ssp_waiting_weeks holds the part the earlier rules did not "
        "pay. Negative values count as 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "week"
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.157",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/157",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.155, as at 5 April 2026",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/155/2026-04-05",
        ),
    ]
