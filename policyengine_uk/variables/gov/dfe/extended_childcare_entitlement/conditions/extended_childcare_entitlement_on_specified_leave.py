from policyengine_uk.model_api import *


class extended_childcare_entitlement_on_specified_leave(Variable):
    value_type = bool
    entity = Person
    label = (
        "on leave that waives the minimum income for the extended childcare entitlement"
    )
    documentation = (
        "Whether this parent is on parental or sick leave, or statutory pay "
        "for it (tax_free_childcare_qualifying_temporary_absence), or, from 6 "
        "April 2024, on carer's leave (tax_free_childcare_on_carers_leave). "
        "SI 2022/1134 reg 16(3) and (4) keep them in qualifying paid work "
        "without the minimum income, as SI 2016/1257 reg 8 did for parental "
        "and sick leave before December 2022. Tax-Free Childcare counts "
        "carer's leave only beside a working partner; these hours count it "
        "for a lone parent too."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/16",
        "https://www.legislation.gov.uk/uksi/2016/1257/regulation/8/made",
    )

    def formula(person, period, parameters):
        # The same instrument, SI 2024/266, began carer's leave for both.
        carers_leave_counts = parameters(
            period
        ).gov.hmrc.tax_free_childcare.carers_leave_qualifies
        return person("tax_free_childcare_qualifying_temporary_absence", period) | (
            person("tax_free_childcare_on_carers_leave", period) & carers_leave_counts
        )
