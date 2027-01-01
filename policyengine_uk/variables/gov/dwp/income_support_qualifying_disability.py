from policyengine_uk.model_api import *


class income_support_qualifying_disability(Variable):
    value_type = bool
    entity = BenUnit
    label = "Adult meets an Income Support disability premium condition"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2"

    def formula(benunit, period, parameters):
        person = benunit.members
        # The shared premium already recognises Scottish ADP (from 2022).
        return (benunit("disability_premium", period) > 0) | benunit.any(
            person("is_claimant_or_partner", period)
            # Sch 2 para 11(1)(b)(ii) tests the award holder's own age.
            & ~person("has_attained_state_pension_credit_qualifying_age", period)
            & (
                # Sch. 2 para. 7(1)(a) looks past the overlapping benefits rules.
                (person("sda_pre_overlap", period) > 0)
                | (person("dla_m", period) > 0)
                | (person("dla_sc", period) > 0)
                | (person("pip_dl", period) > 0)
                | (person("pip_m", period) > 0)
                | (person("armed_forces_independence_payment", period) > 0)
                | (person("attendance_allowance_for_annual_tests", period) > 0)
                | person("is_blind", period)
                | (
                    (person("incapacity_benefit", period) > 0)
                    & (person("incapacity_benefit_long_term", period) == 1)
                )
                | (
                    (person("war_pension_mobility_supplement", period) > 0)
                    & (person("afcs", period) > 0)
                )
            )
        )
