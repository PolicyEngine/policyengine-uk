from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.packaging_epr import MATERIALS


class firm_packaging_threshold_tonnes(Variable):
    value_type = float
    entity = Firm
    label = "Firm packaging tonnes for the packaging EPR large producer test"
    documentation = (
        "Packaging tonnes tested against the large producer tonnage "
        "threshold for packaging extended producer responsibility. In law "
        "(SI 2024/1332 reg 24(1)(b), (5) and (6) with reg 60(1)(b)) it is "
        "all packaging the firm supplied as a producer, household or not, "
        "less exempt packaging, in the calendar year three years before the "
        "model year; GOV.UK guidance describes the test one year later. The "
        "model reads no earlier year: the default is the sum of the eight "
        "firm_packaging_household_tonnes inputs of the model year, negative "
        "values counting as 0. Those inputs hold household tonnes supplied "
        "in the year before the model year, a floor for that year's total "
        "packaging, used as a stand-in for the year the law tests. "
        "firm_is_large_packaging_producer rounds the amount to the nearest "
        "tonne (reg 24(6)). Supply this where the tonnes of the year the law "
        "tests are known."
    )
    definition_period = YEAR
    unit = "tonne"
    reference = (
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/24",
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/60",
        "https://www.gov.uk/guidance/extended-producer-responsibility-for-packaging-who-is-affected-and-what-to-do",
    )

    def formula(firm, period, parameters):
        tonnes = 0
        for material in MATERIALS:
            variable = f"firm_packaging_household_tonnes_{material}"
            tonnes = tonnes + max_(firm(variable, period), 0)
        return tonnes
