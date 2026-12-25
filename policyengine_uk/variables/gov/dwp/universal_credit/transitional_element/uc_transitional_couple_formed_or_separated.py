from policyengine_uk.model_api import *


class uc_transitional_couple_formed_or_separated(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = MONTH
    default_value = False
    label = "Couple formed or separated in an assessment period of a protected award"
    documentation = (
        "True when, in the assessment period that starts in this month, joint "
        "claimants stop being a couple or join a different couple, or a "
        "single claimant joins a couple. Leave it false for a claimant who "
        "may still claim as a single person because the partner is ineligible "
        "(SI 2013/376 reg 3(3); SR 2016/216 reg 3(2)). It ends the "
        "transitional element and the capital disregard from that period on."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/56",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/57",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return False
