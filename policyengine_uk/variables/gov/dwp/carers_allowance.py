from policyengine_uk.model_api import *
from policyengine_uk.utils.carers_allowance_taper import (
    allowance_after_overlap,
    calculated_by_model,
)
from policyengine_uk.variables.gov.dwp.carers_allowance_pre_couple_limit import (
    carers_allowance_pre_couple_limit,
)
from policyengine_uk.variables.gov.dwp.carers_allowance_pre_overlap import (
    carers_allowance_pre_overlap,
)


class carers_allowance(Variable):
    value_type = float
    entity = Person
    label = "Carer's Allowance"
    documentation = (
        "Carer's Allowance payable after the overlapping-benefit adjustment: "
        "any other personal benefit that overlaps with it, such as State "
        "Pension, reduces the allowance, and the model pays only the balance. "
        "The model compares annual amounts, which gives the weekly rule's "
        "result when the overlapping benefit pays a constant rate all year. "
        "Where the overlapping benefit exceeds the carer rate in some weeks "
        "and falls short of it or stops in others, for example when it starts "
        "partway through the year, the annual comparison pays less than the "
        "weekly rule would; annual inputs carry no dates to do better. A war "
        "widow's pension is the exception: war_widows_pension_weeks gives "
        "the pension duration. A full-year pension comes off for the award "
        "weeks only. Before the taper, whole multiples of the weekly rate "
        "give the award weeks. Where the duration is unknown or both periods "
        "are partial, the model leaves the pension out. It does not "
        "come off in Northern Ireland, whose own rule is still to be read. In the "
        "year the Budget 2026 earnings taper starts, overlapping benefits "
        "come off only for the share of the year the allowance pays for. A "
        "carers_allowance_pre_overlap or carers_allowance_pre_couple_limit "
        "that an input supplies, or that a reform neutralizes, calculates "
        "with a formula of its own or otherwise changes, carries no dates, so "
        "other benefits come off in full. The payment "
        "reads the stage before the couple restriction only where the model "
        "calculates the award before overlap. Less than half a penny for the "
        "year is nil."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/70",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/4",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/12",
    )

    def formula(person, period, parameters):
        # The model's allowance rates and eligibility start in 2015.
        if period.start.year < 2015:
            return person.empty_array()
        pre_overlap = person("carers_allowance_pre_overlap", period)
        modelled = calculated_by_model(person, period, carers_allowance_pre_overlap)
        return allowance_after_overlap(
            person,
            period,
            parameters,
            pre_overlap,
            carers_allowance_pre_couple_limit if modelled else None,
        )
