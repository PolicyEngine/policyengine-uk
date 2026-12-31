from policyengine_uk.model_api import *


class housing_benefit_non_dep_deductions_claimant_exempt(Variable):
    value_type = bool
    entity = BenUnit
    label = "Exempt from all Housing Benefit non-dependant deductions"
    documentation = (
        "The council makes no deduction for any non-dependant if the claimant or partner "
        "is blind or receives Attendance Allowance, the DLA care component, the "
        "PIP daily living component or Armed Forces Independence Payment (SI "
        "2006/213 reg 74(6); SI 2006/214 reg 55(6)). The Scottish equivalents "
        "include the Adult Disability Payment daily living and Child Disability "
        "Payment care components."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        qualifying = (
            person("is_blind", period)
            | (person("attendance_allowance_for_annual_tests", period) > 0)
            | (person("dla_sc", period) > 0)
            | (person("pip_dl", period) > 0)
            | (person("adp_daily_living", period) > 0)
            | (person("cdp_care", period) > 0)
            | (person("armed_forces_independence_payment", period) > 0)
        )
        return benunit.any(claimant_or_partner & qualifying)
