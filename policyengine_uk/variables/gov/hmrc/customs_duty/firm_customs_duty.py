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
        "Import VAT is not included: firm VAT covers it. "
        "Not modelled: duty charged under Union customs legislation (the EU "
        "tariff) on goods entering Northern Ireland that are at risk of "
        "moving into the EU (s.30A(3) and (5)). Leave it out of both inputs, "
        "so firm_tax leaves it out. HMRC's Duty Reimbursement Scheme, which "
        "repays or remits that EU duty on at-risk goods that, for example, "
        "are sold or consumed in Northern Ireland or move on to Great "
        "Britain, is not modelled either, as the duty it repays is left out. "
        "Duty on goods entering Northern Ireland "
        "that is charged at the UK tariff (Customs (Northern Ireland) (EU "
        "Exit) Regulations 2020 reg 7) follows the same split as any other "
        "import. "
        "Years before 2021-22 give 0. Before 31 December 2020 customs duty was "
        "charged under EU law and is not modelled; 2020-21, when this Act "
        "applied for part of the year, is not modelled either. With both "
        "inputs at their default of 0 the duty is 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2018/22/section/1",
        "https://www.legislation.gov.uk/ukpga/2018/22/section/4",
        "https://www.legislation.gov.uk/ukpga/2018/22/section/6",
        "https://www.legislation.gov.uk/ukpga/2018/22/section/7",
        "https://www.legislation.gov.uk/ukpga/2018/22/section/8",
        "https://www.legislation.gov.uk/ukpga/2018/22/section/30A",
        "https://www.legislation.gov.uk/uksi/2020/1605/regulation/7",
    )

    def formula_2021(firm, period, parameters):
        scale = parameters(
            period
        ).gov.contrib.policyengine.firm.customs.standard_rate_scale
        standard = max_(firm("firm_customs_duty_at_standard_rates", period), 0)
        other = max_(firm("firm_customs_duty_at_other_rates", period), 0)
        return standard * scale + other
