from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_is_large_packaging_producer(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is a large producer under packaging EPR"
    documentation = (
        "Whether the firm is a large producer, liable for packaging extended "
        "producer responsibility disposal fees: its "
        "firm_packaging_threshold_turnover is more than the turnover "
        "threshold and its firm_packaging_threshold_tonnes is more than the "
        "tonnage threshold (SI 2024/1332 reg 24(1)). Both tests are 'more "
        "than', so a firm exactly at a threshold is not large. The company "
        "group test (Sch 9), under which every producer in a group that "
        "passes together is large, is not modelled: set this directly for "
        "such a firm. Small producers report but pay no disposal fee."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/24",
        "https://www.legislation.gov.uk/uksi/2024/1332/schedule/9/paragraph/2",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.defra.packaging_epr.large_producer
        turnover = firm("firm_packaging_threshold_turnover", period)
        tonnes = firm("firm_packaging_threshold_tonnes", period)
        return (turnover > p.turnover_threshold) & (tonnes > p.tonnage_threshold)
