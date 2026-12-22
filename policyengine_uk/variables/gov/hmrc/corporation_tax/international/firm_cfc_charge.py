from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_cfc_charge(Variable):
    value_type = float
    entity = Firm
    label = "Controlled foreign companies charge"
    documentation = (
        "The CFC charge on a chargeable company (Taxation (International and "
        "Other Provisions) Act 2010 s.371BC(1) step 5): corporation tax at "
        "the appropriate rate (firm_cfc_appropriate_rate) on its share of "
        "the CFCs' chargeable profits "
        "(firm_cfc_apportioned_chargeable_profits), less its share of their "
        "creditable tax (firm_cfc_apportioned_creditable_tax), and never "
        "below 0. It is charged as if it were corporation tax for the "
        "company's accounting period, but outside its taxable total profits "
        "(CT600 box 490, after the net corporation tax liability in box "
        "475), so it is not in corporation_tax and no double taxation "
        "relief, loss or credit computed in the model reduces it: the relief "
        "against the sum charged (s.371UD) was repealed by Finance (No. 2) "
        "Act 2015 s.36. Not "
        "modelled: the bank surcharge added for a banking company "
        "(s.371BI), the policyholders' rate for life insurers (s.371BH) and "
        "the separate Northern Ireland rate (s.371BC(4) uses the main rate "
        "regardless)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/371BC",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/371BI",
        "https://www.gov.uk/guidance/the-company-tax-return-guide",
    )

    def formula(firm, period, parameters):
        profits = max_(firm("firm_cfc_apportioned_chargeable_profits", period), 0)
        creditable = max_(firm("firm_cfc_apportioned_creditable_tax", period), 0)
        rate = firm("firm_cfc_appropriate_rate", period)
        return max_(rate * profits - creditable, 0)
