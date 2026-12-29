from policyengine_uk.model_api import *
from policyengine_uk.utils.overlapping_benefits import in_northern_ireland


class incapacity_benefit(Variable):
    label = "Incapacity Benefit"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    reference = (
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/6",
        "https://www.legislation.gov.uk/uksi/1979/597/schedule/1",
    )
    documentation = (
        "In Great Britain the reported award is treated as the amount before "
        "overlap, at a constant weekly rate. A war widow's pension reduces it "
        "only in the weeks of the pension. Enter a known net award directly."
    )

    def formula(person, period, parameters):
        award = person("incapacity_benefit_reported", period)
        pension = max_(0, person("war_widows_pension", period))
        weeks = person("war_widows_pension_weeks", period)
        covered = max_(0, award) * min_(1, max_(0, weeks) / WEEKS_IN_YEAR)
        return where(
            in_northern_ireland(person, period), award, award - min_(covered, pension)
        )
