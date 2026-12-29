from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_employer_ni import (
    earnings_above_secondary_threshold,
    secondary_threshold,
)


class firm_class_1_earnings_above_secondary_threshold(Variable):
    value_type = float
    entity = Firm
    label = "Firm Class 1 earnings above the secondary threshold"
    documentation = (
        "Total of each employee's Class 1 earnings above the secondary "
        "threshold (SSCBA 1992 s.9). Supply it as an input where per-employee "
        "pay is known. Otherwise the formula removes any employees supplied "
        "as paid at or below the annual secondary threshold "
        "(firm_employees_below_secondary_threshold and "
        "firm_paybill_below_secondary_threshold), then assumes the rest are "
        "paid above the threshold: the remaining paybill less the "
        "remaining headcount times the threshold, floored at zero. This is "
        "exact when every remaining employee earns above the threshold. With "
        "no split supplied (both 0) it is the plain average-pay "
        "approximation, which understates the base where some staff earn "
        "below the threshold, since their unused threshold is netted against "
        "others' pay. The threshold is applied annually rather than per "
        "earnings period. Inconsistent inputs are clipped silently: the "
        "headcount at or below the threshold is floored at zero and capped "
        "at firm_employees, and their paybill is floored at zero and capped "
        "at the lower of the paybill and that headcount times the threshold. "
        "The paybill is firm_paybill_after_minimum_wage, firm_paybill plus "
        "any pay needed to meet the minimum wage; with a pay split supplied, "
        "that extra pay all falls in the remaining group, which overstates "
        "the base if the low-paid staff are at or below the threshold."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.9",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/9",
        ),
    ]

    def formula(firm, period, parameters):
        return earnings_above_secondary_threshold(
            firm,
            period,
            paybill=firm("firm_paybill_after_minimum_wage", period),
            threshold=secondary_threshold(parameters(period)),
        )
