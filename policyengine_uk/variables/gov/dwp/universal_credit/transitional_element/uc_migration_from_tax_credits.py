from policyengine_uk.model_api import *


class uc_migration_from_tax_credits(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    default_value = False
    label = "Migration claim by someone entitled to tax credits"
    documentation = (
        "True when a claim made by the final deadline, by a claimant or joint "
        "claimants who all had migration notices, came from someone entitled "
        "to an award of a tax credit on the migration day. Enter it for the "
        "calendar year the first assessment period starts. A value under "
        "another year has no effect. It allows a transitional capital "
        "disregard. Unlike the transitional element, the disregard does not "
        "depend on the couple staying the same between the notice and the "
        "claim, so it does not need uc_migration_claim."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/48",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/50",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/51",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/49",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/51",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/52",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return False
