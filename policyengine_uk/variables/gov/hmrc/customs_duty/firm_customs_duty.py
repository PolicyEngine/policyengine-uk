from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_customs_duty(Variable):
    value_type = float
    entity = Firm
    label = "Customs duty on the firm"
    documentation = (
        "Import duty the firm pays as the person liable (Taxation "
        "(Cross-border Trade) Act 2018 ss.1, 4 and 6): the duty it supplies "
        "as paid at standard tariff rates (firm_customs_duty_at_standard_rates) "
        "times gov.contrib.policyengine.firm.customs.standard_rate_scale, "
        "plus the duty it supplies as paid at other rates "
        "(firm_customs_duty_at_other_rates), each floored at 0. Both are "
        "amounts supplied by the firm from its own customs records, not the "
        "tariff: the tariff sets a rate for each commodity code, origin, "
        "quota and procedure, and the model holds none of it. The baseline "
        "is therefore exact if the firm supplies its record. The only reform "
        "it can run is a uniform proportional change to the standard rates, "
        "through the scale, which ignores preferential rates that a cut "
        "would undercut. It cannot run a change to one product's rate, a "
        "preference or trade agreement change, a quota change or a trade "
        "remedy: those need a line-level calculator outside the model, which "
        "would supply both inputs under each scenario. No public source "
        "gives duty by firm; the linked customs data are secure-access only. "
        "Import VAT is not included: firm VAT covers it. The Act charges "
        "import duty from 31 December 2020. The rule has no start year: an "
        "amount supplied for a year before 2021 is counted as supplied, "
        "though this Act did not charge it. With both inputs at their "
        "default of 0 the duty is 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2018/22/section/1",
        "https://www.legislation.gov.uk/ukpga/2018/22/section/4",
        "https://www.legislation.gov.uk/ukpga/2018/22/section/6",
        "https://www.legislation.gov.uk/ukpga/2018/22/section/7",
        "https://www.legislation.gov.uk/ukpga/2018/22/section/8",
    )

    def formula(firm, period, parameters):
        scale = parameters(
            period
        ).gov.contrib.policyengine.firm.customs.standard_rate_scale
        standard = max_(firm("firm_customs_duty_at_standard_rates", period), 0)
        other = max_(firm("firm_customs_duty_at_other_rates", period), 0)
        return standard * scale + other
